using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Security.Principal;

namespace HomeAccess.Identity;

public static class PrivateState
{
    public static void Initialize(IdentitySettings settings)
    {
        var marker = Path.Combine(settings.DataDirectory, ".home-access-state");
        if (Directory.Exists(settings.DataDirectory) && Directory.EnumerateFileSystemEntries(settings.DataDirectory).Any() && !File.Exists(marker))
            throw new InvalidOperationException("Choose an empty dedicated directory, not an existing controller or repository directory.");
        if (File.Exists(Path.Combine(settings.DataDirectory, "identity.sqlite3")) &&
            new[] { "signing", "encryption" }.Any(purpose => !File.Exists(Path.Combine(settings.DataDirectory, "keys", purpose+".pfx"))))
            throw new InvalidOperationException("Existing identity state has missing keys; recover them instead of generating replacements.");
        ProtectDirectory(settings.DataDirectory);
        File.WriteAllText(marker, "Home Access private identity state, version 1");
        ProtectDirectory(Path.Combine(settings.DataDirectory, "keys"));
        ProtectDirectory(Path.Combine(settings.DataDirectory, "session-keys"));
        foreach (var purpose in new[] { "signing", "encryption" })
        {
            var path = Path.Combine(settings.DataDirectory, "keys", purpose+".pfx");
            if (File.Exists(path)) continue;
            using var rsa = RSA.Create(3072);
            var request = new CertificateRequest("CN=HomeAccess-"+purpose, rsa,
                HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
            using var cert = request.CreateSelfSigned(DateTimeOffset.UtcNow.AddMinutes(-5), DateTimeOffset.UtcNow.AddYears(1));
            using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
            stream.Write(cert.Export(X509ContentType.Pfx));
            if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(path, UnixFileMode.UserRead | UnixFileMode.UserWrite);
        }
    }

    public static X509Certificate2 LoadKey(IdentitySettings settings, string purpose)
    {
        VerifyDirectory(settings.DataDirectory);
        VerifyDirectory(Path.Combine(settings.DataDirectory, "keys"));
        var path = Path.Combine(settings.DataDirectory, "keys", purpose+".pfx");
        if (!File.Exists(path)) throw new InvalidOperationException("Initialize protected identity state before starting the service.");
        if (new FileInfo(path).LinkTarget is not null) throw new InvalidOperationException("Identity keys cannot be links.");
        var cert = X509CertificateLoader.LoadPkcs12FromFile(path, null, X509KeyStorageFlags.EphemeralKeySet);
        if (!cert.HasPrivateKey || cert.NotAfter.ToUniversalTime() <= DateTime.UtcNow)
            throw new InvalidOperationException("Identity key is unavailable or expired; recover/rotate it offline.");
        return cert;
    }

    internal static void VerifyDirectory(string path)
    {
        var directory = new DirectoryInfo(path);
        if (!directory.Exists || directory.LinkTarget is not null) throw new InvalidOperationException("Protected identity directory is unavailable.");
        if (OperatingSystem.IsWindows())
        {
            var user = WindowsIdentity.GetCurrent().User!;
            foreach (FileSystemAccessRule rule in directory.GetAccessControl().GetAccessRules(true, true, typeof(SecurityIdentifier)))
                if (rule.AccessControlType == AccessControlType.Allow && rule.IdentityReference != user &&
                    rule.IdentityReference != new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null) &&
                    rule.IdentityReference != new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null))
                    throw new InvalidOperationException("Identity directory grants access outside the operator/system administrators.");
        }
        else if ((File.GetUnixFileMode(path) & (UnixFileMode.GroupRead | UnixFileMode.GroupWrite | UnixFileMode.GroupExecute |
            UnixFileMode.OtherRead | UnixFileMode.OtherWrite | UnixFileMode.OtherExecute)) != 0)
            throw new InvalidOperationException("Identity directories require owner-only permissions.");
    }

    internal static void ProtectDirectory(string path)
    {
        var directory = Directory.CreateDirectory(path);
        if (directory.LinkTarget is not null) throw new InvalidOperationException("Identity state cannot be a directory link.");
        if (OperatingSystem.IsWindows())
        {
            var security = new DirectorySecurity();
            security.SetAccessRuleProtection(true, false);
            security.AddAccessRule(new FileSystemAccessRule(WindowsIdentity.GetCurrent().User!,
                FileSystemRights.FullControl, InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit,
                PropagationFlags.None, AccessControlType.Allow));
            directory.SetAccessControl(security);
        }
        else File.SetUnixFileMode(path, UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
    }
}
