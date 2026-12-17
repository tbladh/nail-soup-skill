using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using HomeAccess.Identity;
using HomeAccess.Persistence;
using HomeAccess.Vault;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Identity;

namespace HomeAccess.Tests;

public sealed class VaultTests
{
    private static VaultPayload Payload => new("credential", "Synthetic hidden title 672910", "hidden-user-672910", "hidden-password-672910", "hidden-note-672910", "https://example.test");

    [Fact]
    public async Task MaintenanceAllowsSignInButBlocksAccountAndVaultWrites()
    {
        using var host=new IdentityHost(vault:true,maintenance:true);await host.InitializeAsync();await host.EnrollAsync(true,"operator");
        using var browser=host.Browser();Assert.Equal(HttpStatusCode.Redirect,(await IdentityHost.LoginAsync(browser,"operator")).StatusCode);
        Assert.Equal(HttpStatusCode.OK,(await browser.GetAsync("/health/live")).StatusCode);
        foreach(var path in new[]{"/admin/accounts","/admin/lease","/account/password","/vault/items"})
            Assert.Equal(HttpStatusCode.ServiceUnavailable,(await browser.PostAsync(path,new FormUrlEncodedContent(new Dictionary<string,string>()))).StatusCode);
        using var scope=host.Services.CreateScope();Assert.Equal(1,await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Users.CountAsync());
    }

    [Fact]
    public async Task EncryptedRecordsEnforceSharingConcurrencyLifecycleAndRestore()
    {
        using var host = new IdentityHost(vault:true); await host.InitializeAsync();
        var admin = await host.EnrollAsync(true,"operator"); var owner = await host.EnrollAsync(false,"owner"); var stranger=await host.EnrollAsync(false,"stranger");
        string id;
        using (var scope=host.Services.CreateScope())
        {
            var vault=scope.ServiceProvider.GetRequiredService<VaultService>();
            id=await vault.Save(owner,null,0,Payload);
            Assert.Equal(Payload,await vault.Reveal(owner,id));
            await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>vault.Reveal(stranger,id));
            Assert.Equal(Payload,await vault.Reveal(admin,id));
            await vault.Grant(owner,id,1,"stranger","read");
            Assert.Equal(Payload,await vault.Reveal(stranger,id));
            await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>vault.Save(stranger,id,2,Payload));
            await vault.Grant(owner,id,2,"stranger","remove");
            await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>vault.Reveal(stranger,id));
            await Assert.ThrowsAsync<InvalidOperationException>(()=>vault.Save(owner,id,1,Payload));
            await vault.Delete(owner,id,3,true);
            await Assert.ThrowsAsync<InvalidOperationException>(()=>vault.Reveal(owner,id));
            await vault.Delete(owner,id,4,false);
            Assert.Equal(Payload,await vault.Reveal(owner,id));
            await vault.VerifyState();
        }
        // Inspect both DB and WAL, without forcing a checkpoint that could hide a leak.
        foreach (var file in Directory.GetFiles(host.State,"identity.sqlite3*"))
        {
            using var stream = new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete);
            using var bytes = new MemoryStream(); stream.CopyTo(bytes);
            var text=Encoding.UTF8.GetString(bytes.ToArray());
            Assert.DoesNotContain("672910",text);
        }
        using (var scope=host.Services.CreateScope())
        {
            var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();
            Assert.Contains(await db.AuditEntries.ToListAsync(), x=>x.Action=="vault.reveal" && x.ActorId==owner && x.SubjectId==id);
            var crypto=scope.ServiceProvider.GetRequiredService<VaultCrypto>();
            var version=await db.VaultVersions.AsNoTracking().FirstAsync();
            version.Ciphertext[0]^=1; Assert.ThrowsAny<CryptographicException>(()=>crypto.Decrypt(version));
        }
        var key=Path.Combine(host.State,"vault-keys","wrap-v1.key"); var saved=File.ReadAllBytes(key); File.Delete(key);
        try
        {
            using var scope=host.Services.CreateScope();
            Assert.Throws<InvalidOperationException>(()=>scope.ServiceProvider.GetRequiredService<VaultCrypto>().Initialize(true));
        }
        finally { File.WriteAllBytes(key,saved); if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(key,UnixFileMode.UserRead|UnixFileMode.UserWrite); }
        using(var scope=host.Services.CreateScope()) await scope.ServiceProvider.GetRequiredService<VaultService>().VerifyState();
    }

    [Fact]
    public async Task BrowserVaultRequiresCsrfAndNeverListsPayloads()
    {
        using var host=new IdentityHost(vault:true); await host.InitializeAsync(); await host.EnrollAsync(true,"operator");
        using var browser=host.Browser(); await IdentityHost.LoginAsync(browser,"operator");
        var page=await browser.GetStringAsync("/vault"); Assert.DoesNotContain("Identity setup",page);
        var token=WebUtility.HtmlDecode(Regex.Match(page,"name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value);
        var values=new Dictionary<string,string> { ["kind"]="credential",["title"]=Payload.Title,["username"]=Payload.Username,["password"]=Payload.Password,["note"]=Payload.Note,["url"]=Payload.Url };
        Assert.Equal(HttpStatusCode.BadRequest,(await browser.PostAsync("/vault/items",new FormUrlEncodedContent(values))).StatusCode);
        values["__RequestVerificationToken"]=token;
        var created=await browser.PostAsync("/vault/items",new FormUrlEncodedContent(values));Assert.Equal(HttpStatusCode.OK,created.StatusCode);
        var id=JsonDocument.Parse(await created.Content.ReadAsStringAsync()).RootElement.GetProperty("id").GetString();
        var list=await browser.GetStringAsync("/vault/items");Assert.Contains(Payload.Title,list);Assert.DoesNotContain(Payload.Password,list);Assert.DoesNotContain(Payload.Note,list);
        var reveal=await browser.PostAsync($"/vault/items/{id}/reveal",new FormUrlEncodedContent(new Dictionary<string,string>{{"__RequestVerificationToken",token}}));
        Assert.Equal(HttpStatusCode.OK,reveal.StatusCode);Assert.Contains(Payload.Password,await reveal.Content.ReadAsStringAsync());Assert.Contains("no-store",reveal.Headers.CacheControl!.ToString());
    }

    [Fact]
    public async Task AuditFailureBlocksRevealAndCiphertextCannotBeRebound()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var owner=await host.EnrollAsync(true,"operator");string id;
        using(var scope=host.Services.CreateScope())
        {
            var vault=scope.ServiceProvider.GetRequiredService<VaultService>();id=await vault.Save(owner,null,0,Payload);
            var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();
            var version=await db.VaultVersions.AsNoTracking().SingleAsync();version.RecordId=Guid.NewGuid().ToString();
            Assert.ThrowsAny<CryptographicException>(()=>scope.ServiceProvider.GetRequiredService<VaultCrypto>().Decrypt(version));
            await db.Database.ExecuteSqlRawAsync("CREATE TRIGGER FailVaultAudit BEFORE INSERT ON AuditEntries WHEN NEW.Action='vault.reveal' BEGIN SELECT RAISE(ABORT, 'synthetic audit unavailable'); END;");
        }
        using(var scope=host.Services.CreateScope())
            await Assert.ThrowsAsync<DbUpdateException>(()=>scope.ServiceProvider.GetRequiredService<VaultService>().Reveal(owner,id));
        using(var scope=host.Services.CreateScope())
        {
            var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();
            Assert.False(await db.AuditEntries.AnyAsync(x=>x.Action=="vault.reveal"));
            await db.Database.ExecuteSqlRawAsync("DROP TRIGGER FailVaultAudit;");
            Assert.Equal(Payload,await scope.ServiceProvider.GetRequiredService<VaultService>().Reveal(owner,id));
        }
    }

    [Fact]
    public async Task InitialSchemaReappliesWithoutChangingAccountOrGeneratingVaultKeys()
    {
        using var host=new IdentityHost();
        using var scope=host.Services.CreateScope();var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();
        var migrator=Microsoft.EntityFrameworkCore.Infrastructure.AccessorExtensions.GetService<Microsoft.EntityFrameworkCore.Migrations.IMigrator>(db);
        await migrator.MigrateAsync();
        await db.Database.ExecuteSqlRawAsync("INSERT INTO AspNetUsers (Id,UserName,NormalizedUserName,Enabled,CreatedAt,EmailConfirmed,PhoneNumberConfirmed,TwoFactorEnabled,LockoutEnabled,AccessFailedCount) VALUES ('original-subject','original-user','ORIGINAL-USER',1,'2026-01-01T00:00:00+00:00',0,0,0,1,0);");
        var signing=File.ReadAllBytes(Path.Combine(host.State,"keys","signing.pfx"));
        await migrator.MigrateAsync();var user=await db.Users.SingleAsync();
        Assert.Equal("original-subject",user.Id);Assert.Equal("original-user",user.UserName);Assert.True(user.Enabled);Assert.Null(user.LeaseExpiresAt);
        Assert.Equal(signing,File.ReadAllBytes(Path.Combine(host.State,"keys","signing.pfx")));
        Assert.False(Directory.Exists(Path.Combine(host.State,"vault-keys")));
    }

    [Fact]
    public async Task StaleHumanSessionCannotRevealOrRenewAndExpiredHumanCannotSignIn()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");string id;
        using(var scope=host.Services.CreateScope())
            id=await scope.ServiceProvider.GetRequiredService<VaultService>().Save(admin,null,0,Payload);
        using var stale=host.Browser();
        using(var scope=host.Services.CreateScope())
        {
            var users=scope.ServiceProvider.GetRequiredService<UserManager<AccessUser>>();var user=(await users.FindByIdAsync(admin))!;
            var options=scope.ServiceProvider.GetRequiredService<Microsoft.Extensions.Options.IOptionsMonitor<Microsoft.AspNetCore.Authentication.Cookies.CookieAuthenticationOptions>>().Get(IdentityConstants.ApplicationScheme);
            var claims=new System.Security.Claims.ClaimsIdentity(new[] {
                new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.NameIdentifier,admin),
                new System.Security.Claims.Claim("AspNet.Identity.SecurityStamp",(await users.GetSecurityStampAsync(user))!),
                new System.Security.Claims.Claim("auth_time",DateTimeOffset.UtcNow.AddMinutes(-6).ToUnixTimeSeconds().ToString())},IdentityConstants.ApplicationScheme);
            var ticket=new Microsoft.AspNetCore.Authentication.AuthenticationTicket(new(claims),new(){ExpiresUtc=DateTimeOffset.UtcNow.AddHours(1)},IdentityConstants.ApplicationScheme);
            stale.DefaultRequestHeaders.Add("Cookie",options.Cookie.Name+"="+options.TicketDataFormat.Protect(ticket));
        }
        var page=await stale.GetStringAsync("/vault");
        var token=WebUtility.HtmlDecode(Regex.Match(page,"name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value);
        var fields=new Dictionary<string,string>{{"__RequestVerificationToken",token},{"subject",admin},{"leaseMode","days"},{"leaseDays","1"}};
        Assert.Equal(HttpStatusCode.Forbidden,(await stale.PostAsync($"/vault/items/{id}/reveal",new FormUrlEncodedContent(fields))).StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden,(await stale.PostAsync("/vault/transfer/export",new FormUrlEncodedContent(fields))).StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden,(await stale.PostAsync("/vault/transfer/import",new FormUrlEncodedContent(fields))).StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden,(await stale.PostAsync("/admin/lease",new FormUrlEncodedContent(fields))).StatusCode);
        string humanId;
        using(var scope=host.Services.CreateScope())
        {
            var member=await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().EnrollHouseholdAsync(admin,"leased-human",IdentityHost.Password,"human",DateTimeOffset.UtcNow.AddMinutes(2));humanId=member.Id;
            var settings=scope.ServiceProvider.GetRequiredService<IdentitySettings>();Assert.InRange(settings.BoundLifetime(member,TimeSpan.FromHours(4)).TotalSeconds,1,120);
        }
        using var human=host.Browser();await IdentityHost.LoginAsync(human,"leased-human");
        using(var scope=host.Services.CreateScope())
        {
            var users=scope.ServiceProvider.GetRequiredService<UserManager<AccessUser>>();var member=(await users.FindByIdAsync(humanId))!;member.LeaseExpiresAt=DateTimeOffset.UtcNow.AddSeconds(-1);await users.UpdateAsync(member);
        }
        Assert.Equal(HttpStatusCode.Unauthorized,(await human.GetAsync("/account")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized,(await IdentityHost.LoginAsync(human,"leased-human")).StatusCode);
        using(var scope=host.Services.CreateScope()) await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().SetLeaseAsync(admin,humanId,DateTimeOffset.UtcNow.AddDays(1));
        Assert.Equal(HttpStatusCode.Redirect,(await IdentityHost.LoginAsync(human,"leased-human")).StatusCode);
    }

    [Fact]
    public async Task HumanCanRenewBothKindsAndAgentsCannotRenewThemselves()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");
        string agentId;
        using(var scope=host.Services.CreateScope())
        {
            var accounts=scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
            var agent=await accounts.EnrollHouseholdAsync(admin,"leased-agent",IdentityHost.Password,"agent",DateTimeOffset.UtcNow.AddDays(2));agentId=agent.Id;
            var settings=scope.ServiceProvider.GetRequiredService<IdentitySettings>();
            Assert.True(settings.IsAgent(agent));Assert.True(await settings.IsActiveAsync(agent,scope.ServiceProvider.GetRequiredService<UserManager<AccessUser>>()));
            await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>accounts.SetLeaseAsync(agent.Id,agent.Id,DateTimeOffset.UtcNow.AddDays(3)));
            await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>scope.ServiceProvider.GetRequiredService<VaultService>().Save(agent.Id,null,0,Payload));
            await Assert.ThrowsAsync<InvalidOperationException>(()=>accounts.SetLeaseAsync(admin,admin,DateTimeOffset.UtcNow.AddDays(3)));
        }
        using var oldBrowser=host.Browser();await IdentityHost.LoginAsync(oldBrowser,"leased-agent");
        var deadline=DateTimeOffset.UtcNow.AddDays(14);
        using(var scope=host.Services.CreateScope()) await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().SetLeaseAsync(admin,agentId,deadline);
        Assert.NotEqual(HttpStatusCode.OK,(await oldBrowser.GetAsync("/account")).StatusCode);
        using(var scope=host.Services.CreateScope())
        {
            var users=scope.ServiceProvider.GetRequiredService<UserManager<AccessUser>>();var settings=scope.ServiceProvider.GetRequiredService<IdentitySettings>();var agent=(await users.FindByIdAsync(agentId))!;
            Assert.Equal(deadline,settings.LeaseEnd(agent));Assert.True(await settings.IsActiveAsync(agent,users));
            agent.LeaseExpiresAt=DateTimeOffset.UtcNow.AddSeconds(-1);await users.UpdateAsync(agent);
            Assert.False(await settings.IsActiveAsync(agent,users));
        }
    }
}
