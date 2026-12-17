using System.Net;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using HomeAccess.Persistence;
using HomeAccess.Vault;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace HomeAccess.Tests;

public sealed class TransferTests
{
    private static PortableArchive Example()
    {
        var tokenId=Guid.NewGuid().ToString();
        return new("home-access-secrets",1,Guid.NewGuid().ToString(),Guid.NewGuid().ToString(),DateTimeOffset.UtcNow,"handoff","synthetic-cluster",[
            new(tokenId,1,new("token","Unlocking secret","","synthetic unlock 845712","","")),
            new(Guid.NewGuid().ToString(),1,new("credential","Operator login","operator","synthetic credential 845712","notes","https://example.test")),
            new(Guid.NewGuid().ToString(),1,new("key-material","Controller key","","","","",new(Convert.ToBase64String([0,255,1,13,10]),"controller.key","raw",tokenId))),
            new(Guid.NewGuid().ToString(),1,new("secret-file","Recovery data","","","","",new(Convert.ToBase64String(Encoding.UTF8.GetBytes("synthetic file åäö\r\n")),"recovery.json","json"))),
            new(Guid.NewGuid().ToString(),1,new("secure-note","Instructions","","","synthetic private note 845712","")),
            new(Guid.NewGuid().ToString(),1,new("offline-reference","CA custody","","","","",CustodyReference:"Independent operator custody"))
        ]);
    }

    [Fact]
    public async Task RoundTripPreservesTypedBytesAndDependenciesWithoutImportingAuthority()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");
        using var scope=host.Services.CreateScope();var transfer=scope.ServiceProvider.GetRequiredService<VaultTransfer>();var archive=Example();
        var plan=await transfer.Import(admin,archive,false);Assert.Equal(6,plan.Create);Assert.False(plan.Applied);
        var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();Assert.Empty(await db.VaultRecords.ToListAsync());
        var applied=await transfer.Import(admin,archive,false,plan.PlanId);Assert.True(applied.Applied);
        var receipts=await db.VaultImportReceipts.ToListAsync();var ids=await db.VaultRecords.Select(x=>x.Id).ToArrayAsync();
        var exported=await transfer.Export(admin,ids,"synthetic-cluster","handoff");
        Assert.NotEqual(archive.SourceVaultId,exported.SourceVaultId);Assert.Equal(6,exported.Records.Length);
        Assert.Equal(6,await db.AuditEntries.CountAsync(x=>x.Action=="vault.export.record" && x.SubjectId.StartsWith(exported.ArchiveId+":")));
        var key=exported.Records.Single(x=>x.Payload.Kind=="key-material");
        Assert.Equal(new byte[]{0,255,1,13,10},Convert.FromBase64String(key.Payload.Material!.Data));
        Assert.Equal(exported.Records.Single(x=>x.Payload.Kind=="token").Id,key.Payload.Material.UnlockRecordId);
        Assert.Empty(await db.VaultGrants.ToListAsync());Assert.All(await db.VaultRecords.ToListAsync(),r=>Assert.Equal(admin,r.OwnerId));
        Assert.All(receipts,r=>Assert.NotEqual(r.SourceRecordId,r.RecordId));
        var repeat=await transfer.Import(admin,archive,false);Assert.Equal(6,repeat.Unchanged);
        await transfer.Import(admin,archive,false,repeat.PlanId);
        Assert.Equal(6,await db.VaultRecords.CountAsync());Assert.Equal(6,await db.VaultVersions.CountAsync());
        Assert.DoesNotContain("sourceHash",JsonSerializer.Serialize(receipts));
        foreach(var file in Directory.GetFiles(host.State,"identity.sqlite3*"))
        {
            using var stream=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete);
            using var copy=new MemoryStream();await stream.CopyToAsync(copy);var raw=Encoding.UTF8.GetString(copy.ToArray());
            Assert.DoesNotContain("synthetic credential 845712",raw);Assert.DoesNotContain("synthetic private note 845712",raw);
        }
    }

    [Fact]
    public async Task ImportRequiresExplicitNewerUpdatesAndPreservesLocalEdits()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");
        using var scope=host.Services.CreateScope();var transfer=scope.ServiceProvider.GetRequiredService<VaultTransfer>();var archive=Example();
        var plan=await transfer.Import(admin,archive,false);await transfer.Import(admin,archive,false,plan.PlanId);
        var first=archive.Records[0];var newer=archive with { Records=archive.Records.Select(r=>r.Id==first.Id?r with {Revision=2,Payload=r.Payload with {Password="synthetic new value"}}:r).ToArray() };
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Import(admin,newer,false));
        var update=await transfer.Import(admin,newer,true);Assert.Equal(1,update.Update);await transfer.Import(admin,newer,true,update.PlanId);
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Import(admin,archive,true));
        var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();var target=await db.VaultImportReceipts.SingleAsync(x=>x.SourceRecordId==first.Id);
        var vault=scope.ServiceProvider.GetRequiredService<VaultService>();var payload=await vault.Reveal(admin,target.RecordId);
        await vault.Save(admin,target.RecordId,2,payload with {Password="synthetic locally edited value"});
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Import(admin,newer,true));
    }

    [Fact]
    public async Task ImportApprovalCannotBeReusedForAnotherArchiveOrAdministrator()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");
        using var scope=host.Services.CreateScope();
        var second=(await scope.ServiceProvider.GetRequiredService<HomeAccess.Identity.AccountProvisioner>().CreateAdditionalAdministratorAsync(Guid.NewGuid().ToString(),"second",IdentityHost.Password)).Id;
        var transfer=scope.ServiceProvider.GetRequiredService<VaultTransfer>();var archive=Example();
        var preview=await transfer.Import(admin,archive,false);
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Import(second,archive,false,preview.PlanId));
        var changed=archive with {Records=archive.Records.Select((r,index)=>index==0?r with {Payload=r.Payload with {Password="synthetic changed after preview"}}:r).ToArray()};
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Import(admin,changed,false,preview.PlanId));
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Import(admin,archive,false,"invalid approval token"));
        Assert.Empty(await scope.ServiceProvider.GetRequiredService<AccessDbContext>().VaultRecords.ToListAsync());
    }

    [Fact]
    public async Task FailedAuditRollsBackImportAndDeniesExport()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");
        var archive=Example();string planId;
        using(var scope=host.Services.CreateScope())
            planId=(await scope.ServiceProvider.GetRequiredService<VaultTransfer>().Import(admin,archive,false)).PlanId;
        using(var scope=host.Services.CreateScope())
        {
            var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();
            await db.Database.ExecuteSqlRawAsync("CREATE TRIGGER reject_transfer BEFORE INSERT ON AuditEntries BEGIN SELECT RAISE(FAIL, 'audit unavailable'); END;");
            await Assert.ThrowsAsync<DbUpdateException>(()=>scope.ServiceProvider.GetRequiredService<VaultTransfer>().Import(admin,archive,false,planId));
        }
        using(var scope=host.Services.CreateScope())
        {
            var db=scope.ServiceProvider.GetRequiredService<AccessDbContext>();Assert.Empty(await db.VaultRecords.ToListAsync());Assert.Empty(await db.VaultImportReceipts.ToListAsync());
            await db.Database.ExecuteSqlRawAsync("DROP TRIGGER reject_transfer;");
            var vault=scope.ServiceProvider.GetRequiredService<VaultService>();var id=await vault.Save(admin,null,0,archive.Records[0].Payload);
            await db.Database.ExecuteSqlRawAsync("CREATE TRIGGER reject_transfer BEFORE INSERT ON AuditEntries BEGIN SELECT RAISE(FAIL, 'audit unavailable'); END;");
            await Assert.ThrowsAsync<DbUpdateException>(()=>scope.ServiceProvider.GetRequiredService<VaultTransfer>().Export(admin,[id],"synthetic-cluster","handoff"));
        }
    }

    [Fact]
    public async Task TransferRejectsMembersAgentsAndWrongClusters()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");var member=await host.EnrollAsync(false,"member");
        using var scope=host.Services.CreateScope();var archive=Example();var transfer=scope.ServiceProvider.GetRequiredService<VaultTransfer>();
        await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>transfer.Import(member,archive,false));
        var agent=await scope.ServiceProvider.GetRequiredService<HomeAccess.Identity.AccountProvisioner>().EnrollHouseholdAsync(admin,"agent",IdentityHost.Password,"agent",DateTimeOffset.UtcNow.AddDays(1));
        await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>transfer.Import(agent.Id,archive,false));
        var vault=scope.ServiceProvider.GetRequiredService<VaultService>();var id=await vault.Save(admin,null,0,archive.Records[0].Payload with {Context=new("cluster-one","access")});
        await Assert.ThrowsAsync<InvalidOperationException>(()=>transfer.Export(admin,[id],"cluster-two","handoff"));
        await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>transfer.Export(member,[id],"cluster-one","handoff"));
    }

    [Fact]
    public void StrictFormatRejectsAmbiguityOfflineUploadsAndMissingDependencies()
    {
        var archive=Example();archive.Validate();
        Assert.Throws<InvalidOperationException>(()=>(archive with {Schema=2}).Validate());
        Assert.Throws<InvalidOperationException>(()=>(archive with {Records=archive.Records.Skip(1).ToArray()}).Validate());
        Assert.Throws<InvalidOperationException>(()=>(archive with {OfflineRecords=[archive.Records[0]]}).Validate());
        var json=JsonSerializer.Serialize(archive,PortableArchive.Json);
        Assert.Throws<JsonException>(()=>JsonSerializer.Deserialize<PortableArchive>(json.Replace("\"schema\":1","\"schema\":1,\"schema\":1"),PortableArchive.Json));
        Assert.Throws<JsonException>(()=>JsonSerializer.Deserialize<PortableArchive>(json.Replace("\"schema\":1","\"schema\":1,\"commands\":[]"),PortableArchive.Json));
        Assert.Throws<InvalidOperationException>(()=>new VaultPayload("secret-file","Invalid","","","","",new("AA==","../key","raw")).Validate());
        Assert.Throws<InvalidOperationException>(()=>new VaultPayload("offline-reference","Invalid","","","secret payload","",CustodyReference:"external").Validate());
    }

    [Fact]
    public async Task TransferHttpRequiresCsrfAndFreshHumanSignIn()
    {
        using var host=new IdentityHost(vault:true);await host.InitializeAsync();var admin=await host.EnrollAsync(true,"operator");
        string id;using(var scope=host.Services.CreateScope())id=await scope.ServiceProvider.GetRequiredService<VaultService>().Save(admin,null,0,Example().Records[0].Payload);
        using var browser=host.Browser();await IdentityHost.LoginAsync(browser,"operator");
        Assert.Equal(HttpStatusCode.BadRequest,(await browser.PostAsync("/vault/transfer/export",new FormUrlEncodedContent(new Dictionary<string,string>()))).StatusCode);
        var page=await browser.GetStringAsync("/vault");var csrf=WebUtility.HtmlDecode(Regex.Match(page,"name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value);
        var fields=new Dictionary<string,string>{{"__RequestVerificationToken",csrf},{"ids",id},{"clusterId","synthetic-cluster"},{"profile","handoff"}};
        var response=await browser.PostAsync("/vault/transfer/export",new FormUrlEncodedContent(fields));
        Assert.Equal(HttpStatusCode.OK,response.StatusCode);Assert.Contains("no-store",response.Headers.CacheControl!.ToString());
        var archive=JsonSerializer.Deserialize<PortableArchive>(await response.Content.ReadAsStringAsync(),PortableArchive.Json)!;archive.Validate();
        Assert.Single(archive.Records);
    }
}
