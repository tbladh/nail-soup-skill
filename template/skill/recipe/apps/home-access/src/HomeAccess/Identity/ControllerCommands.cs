using System.Security.Cryptography;
using System.Text;
using HomeAccess.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.DataProtection;

namespace HomeAccess.Identity;

public static class ControllerCommands
{
    public static async Task ExecuteAsync(WebApplication app, string operation)
    {
        using var scope = app.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AccessDbContext>();
        if (operation == "initialize-vault")
        {
            await db.Database.MigrateAsync();
            scope.ServiceProvider.GetRequiredService<HomeAccess.Vault.VaultCrypto>().Initialize(await db.VaultRecords.AnyAsync());
            await scope.ServiceProvider.GetRequiredService<HomeAccess.Vault.VaultService>().VerifyState();
            Console.WriteLine("Vault schema and protected wrapping key verified. No credentials imported.");
            return;
        }
        if (operation == "initialize")
        {
            await db.Database.MigrateAsync();
            if (app.Configuration.GetValue<bool>("HomeAccess:VaultEnabled"))
                scope.ServiceProvider.GetRequiredService<HomeAccess.Vault.VaultCrypto>().Initialize(await db.VaultRecords.AnyAsync());
            var settings = scope.ServiceProvider.GetRequiredService<IdentitySettings>();
            var protector = scope.ServiceProvider.GetRequiredService<IDataProtectionProvider>().CreateProtector("HomeAccess.RecoveryVerification.v1");
            var canary = Path.Combine(settings.DataDirectory, "recovery-canary");
            if (!File.Exists(canary)) File.WriteAllText(canary, protector.Protect("home-access-recovery-v1"));
            Console.WriteLine("Identity schema initialized. No accounts were created.");
            return;
        }
        if (operation == "verify-state")
        {
            var settings = scope.ServiceProvider.GetRequiredService<IdentitySettings>();
            if (!await db.Database.CanConnectAsync() || (await db.Database.GetPendingMigrationsAsync()).Any())
                throw new InvalidOperationException("Restored schema is unavailable or incompatible.");
            var protector = scope.ServiceProvider.GetRequiredService<IDataProtectionProvider>().CreateProtector("HomeAccess.RecoveryVerification.v1");
            if (protector.Unprotect(File.ReadAllText(Path.Combine(settings.DataDirectory, "recovery-canary"))) != "home-access-recovery-v1")
                throw new InvalidOperationException("Recovery key verification failed.");
            using var cert = PrivateState.LoadKey(settings, "signing");
            using var key = System.Security.Cryptography.X509Certificates.RSACertificateExtensions.GetRSAPrivateKey(cert)!;
            var challenge = "home-access-recovery-v1"u8.ToArray();
            var signature = key.SignData(challenge, System.Security.Cryptography.HashAlgorithmName.SHA256,
                System.Security.Cryptography.RSASignaturePadding.Pkcs1);
            using var publicKey = System.Security.Cryptography.X509Certificates.RSACertificateExtensions.GetRSAPublicKey(cert)!;
            if (!publicKey.VerifyData(challenge, signature, System.Security.Cryptography.HashAlgorithmName.SHA256,
                    System.Security.Cryptography.RSASignaturePadding.Pkcs1)) throw new InvalidOperationException("Signing key verification failed.");
            Console.WriteLine("Restored schema, encrypted session key and private signing key verified. No accounts changed.");
            if (scope.ServiceProvider.GetRequiredService<HomeAccess.Vault.VaultCrypto>().HasState || await db.VaultRecords.AnyAsync())
            {
                await scope.ServiceProvider.GetRequiredService<HomeAccess.Vault.VaultService>().VerifyState();
                Console.WriteLine("Restored vault key and every retained encrypted version verified.");
            }
            return;
        }
        if (operation is "register-client" or "register-confidential-client")
        {
            var registration = scope.ServiceProvider.GetRequiredService<ClientRegistration>();
            if (operation == "register-confidential-client")
                await registration.RegisterConfidentialAsync(app.Configuration["client"] ?? "", app.Configuration["redirect"] ?? "",
                    File.ReadAllText(app.Configuration["secret-file"] ?? throw new InvalidOperationException("Supply a protected secret-file path.")).Trim());
            else await registration.RegisterAsync(app.Configuration["client"] ?? "", app.Configuration["redirect"] ?? "");
            Console.WriteLine("Exact-redirect PKCE client registered. Platform role claims are not granted.");
            return;
        }
        if (operation == "enroll-agent")
        {
            var settings = scope.ServiceProvider.GetRequiredService<IdentitySettings>();
            var subject = app.Configuration["subject"] ?? "";
            if (!settings.IsAgent(subject) || settings.AgentExpiresAt <= DateTimeOffset.UtcNow)
                throw new InvalidOperationException("Configure the exact agent subject and an unexpired absolute deadline first.");
            var users = scope.ServiceProvider.GetRequiredService<Microsoft.AspNetCore.Identity.UserManager<AccessUser>>();
            var agentName = app.Configuration["username"] ?? throw new InvalidOperationException("Supply the explicit agent username.");
            var agentPassword = File.ReadAllText(app.Configuration["secret-file"] ?? throw new InvalidOperationException("Supply protected stdin/file.")).Trim();
            if (await users.FindByIdAsync(subject) is { } existing)
            {
                if (existing.UserName != agentName || !await users.CheckPasswordAsync(existing,agentPassword))
                    throw new InvalidOperationException("Existing agent differs; explicit recovery is required.");
            }
            else await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().CreateAdditionalAdministratorAsync(subject,agentName,agentPassword);
            Console.WriteLine("Time-bounded administrator agent provisioned and audited. No password displayed.");
            return;
        }
        if (operation is not ("bootstrap-operator" or "enroll-household" or "enroll-administrator" or "recover-operator"))
            throw new InvalidOperationException("Unknown controller operation.");
        var id = app.Configuration["subject"];
        if (!Guid.TryParseExact(id, "D", out _)) throw new InvalidOperationException("Supply --subject with an explicit UUID before provisioning.");
        if (Console.IsInputRedirected) throw new InvalidOperationException("Account provisioning requires a protected interactive terminal.");
        if (operation == "recover-operator")
        {
            Console.WriteLine("Recovery replaces this administrator's password, removes all enrolled passkeys and revokes sessions/tokens.");
            Console.Write("Type the exact subject UUID to confirm; any other input cancels: ");
            if (Console.ReadLine() != id) throw new OperationCanceledException("Recovery cancelled.");
        }
        Console.Write("Username: ");
        var name = Console.ReadLine() ?? "";
        var password = NewPassword(operation is "bootstrap-operator" or "recover-operator");
        var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
        if (operation == "recover-operator") await accounts.RecoverOperatorAsync(id!, name, password);
        else if (operation == "enroll-administrator") await accounts.CreateAdditionalAdministratorAsync(id!, name, password);
        else await accounts.CreateAsync(id!, name, password, operation == "bootstrap-operator");
        Console.WriteLine("Account provisioned and audited. Subject: "+id);
    }

    private static string NewPassword(bool master)
    {
        if (master)
        {
            if (Console.IsOutputRedirected)
                throw new InvalidOperationException("Open a private interactive terminal for master account setup.");
            Console.Write("Master password (minimum 16 characters). Press E to enter or G to generate and show once. Esc cancels. ");
            while (true)
            {
                var choice = Console.ReadKey(true).Key;
                if (choice == ConsoleKey.Escape) throw new OperationCanceledException("Cancelled.");
                if (choice == ConsoleKey.E) break;
                if (choice != ConsoleKey.G) continue;

                var generated = Convert.ToHexString(RandomNumberGenerator.GetBytes(24));
                Console.WriteLine();
                Console.WriteLine("Save this master password in your password manager. Enter confirms, Esc cancels.");
                Console.Write(generated);
                try
                {
                    while (true)
                    {
                        var key = Console.ReadKey(true).Key;
                        if (key == ConsoleKey.Enter) return generated;
                        if (key == ConsoleKey.Escape) throw new OperationCanceledException("Cancelled.");
                    }
                }
                finally
                {
                    Console.Write("\r" + new string(' ', generated.Length) + "\r\n");
                }
            }
            Console.WriteLine();
        }
        while (true)
        {
            var password = Secret("Initial password (at least 16 characters, Esc cancels): ");
            if (password.Length < 16)
            {
                Console.WriteLine("Too short. Try again.");
                continue;
            }
            if (password == Secret("Repeat initial password: ")) return password;
            Console.WriteLine("Passwords differ. Try again.");
        }
    }

    private static string Secret(string prompt)
    {
        Console.Write(prompt);
        var value = new StringBuilder();
        while (true)
        {
            var key = Console.ReadKey(true);
            if (key.Key == ConsoleKey.Enter) break;
            if (key.Key == ConsoleKey.Escape) throw new OperationCanceledException("Cancelled; no account created.");
            if (key.Key == ConsoleKey.Backspace) { if (value.Length > 0) value.Length--; }
            else if (!char.IsControl(key.KeyChar)) value.Append(key.KeyChar);
        }
        Console.WriteLine();
        return value.ToString();
    }
}
