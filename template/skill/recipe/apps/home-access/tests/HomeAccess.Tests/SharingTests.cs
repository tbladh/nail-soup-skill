using HomeAccess.Identity;
using HomeAccess.Persistence;
using HomeAccess.Vault;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace HomeAccess.Tests;

public sealed class SharingTests
{
    [Fact]
    public async Task SelectorListsEligibleHumansAndAllowsRemovalOfUnavailableAccounts()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var owner=await host.EnrollAsync(true,"owner");
        var recipient=await host.EnrollAsync(false,"recipient");var unavailable=await host.EnrollAsync(false,"unavailable");
        using var scope=host.Services.CreateScope();var vault=scope.ServiceProvider.GetRequiredService<VaultService>();
        var accounts=scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
        await accounts.CreateAdditionalAdministratorAsync(Guid.NewGuid().ToString(),"implicit-admin",IdentityHost.Password);
        await accounts.EnrollHouseholdAsync(owner,"agent",IdentityHost.Password,"agent",DateTimeOffset.UtcNow.AddDays(1));
        var id=await vault.Save(owner,null,0,new("credential","Synthetic sharing item","","synthetic secret 9471","",""));
        var choices=await vault.Recipients(owner,id);
        Assert.Equal(new[]{"recipient","unavailable"},choices.Select(x=>x.Username));Assert.All(choices,x=>Assert.True(x.CanGrant));
        await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>vault.Recipients(recipient,id));
        await vault.Grant(owner,id,1,"recipient","read");
        await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>vault.Recipients(recipient,id));
        await vault.Grant(owner,id,2,"unavailable","read");
        await accounts.SetEnabledAsync(owner,unavailable,false);
        var disabled=(await vault.Recipients(owner,id)).Single(x=>x.Username=="unavailable");Assert.False(disabled.CanGrant);
        await Assert.ThrowsAsync<InvalidOperationException>(()=>vault.Grant(owner,id,3,"unavailable","edit"));
        await vault.Grant(owner,id,3,"unavailable","remove");
        Assert.DoesNotContain(await vault.Recipients(owner,id),x=>x.Username=="unavailable");
        var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();Assert.False(await db.VaultGrants.AnyAsync(x=>x.RecordId==id&&x.PrincipalId==unavailable));
    }

    [Fact]
    public async Task AccountDirectoryIsNotReleasedWhenAuditCannotCommit()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var owner=await host.EnrollAsync(true,"owner");await host.EnrollAsync(false,"recipient");
        using var scope=host.Services.CreateScope();var vault=scope.ServiceProvider.GetRequiredService<VaultService>();
        var id=await vault.Save(owner,null,0,new("secure-note","Synthetic item","","","synthetic note",""));
        await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Database.ExecuteSqlRawAsync("CREATE TRIGGER reject_recipient_audit BEFORE INSERT ON AuditEntries BEGIN SELECT RAISE(FAIL, 'audit unavailable'); END;");
        await Assert.ThrowsAsync<DbUpdateException>(()=>vault.Recipients(owner,id));
    }
}
