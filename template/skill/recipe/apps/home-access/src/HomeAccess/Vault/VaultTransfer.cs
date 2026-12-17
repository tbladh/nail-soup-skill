using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using HomeAccess.Identity;
using HomeAccess.Persistence;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.DataProtection;

namespace HomeAccess.Vault;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PortableRecord(string Id, int Revision, VaultPayload Payload);
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record PortableArchive(string Format, int Schema, string ArchiveId, string SourceVaultId,
    DateTimeOffset CreatedAt, string Profile, string ClusterId, PortableRecord[] Records, PortableRecord[]? OfflineRecords = null)
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow, MaxDepth = 16, AllowDuplicateProperties = false,
        PropertyNameCaseInsensitive = false };
    public void Validate()
    {
        if (Format != "home-access-secrets" || Schema != 1 || !Guid.TryParseExact(ArchiveId,"D",out _) ||
            !Guid.TryParseExact(SourceVaultId,"D",out _) || Profile is not ("transfer" or "handoff") ||
            string.IsNullOrWhiteSpace(ClusterId) || ClusterId.Length > 128 || Records is null || Records.Length is 0 or > 128 ||
            CreatedAt == default || CreatedAt > DateTimeOffset.UtcNow.AddMinutes(5) ||
            Records.Select(x=>x.Id).Distinct().Count()!=Records.Length || JsonSerializer.SerializeToUtf8Bytes(this,Json).Length > 2*1024*1024)
            throw new InvalidOperationException("Unsupported or invalid portable archive.");
        if (OfflineRecords is { Length: > 0 }) throw new InvalidOperationException("Offline payloads must be removed by controller tooling before online import.");
        foreach (var record in Records)
        {
            if (!Guid.TryParseExact(record.Id,"D",out _) || record.Revision < 1)
                throw new InvalidOperationException("Invalid record identity or revision.");
            record.Payload.Validate();
            if (record.Payload.Context is { } context && context.ClusterId != ClusterId)
                throw new InvalidOperationException("Record belongs to a different cluster.");
            if (record.Payload.Material?.UnlockRecordId is { } dependency && !Records.Any(x=>x.Id==dependency && x.Payload.Kind is "credential" or "token"))
                throw new InvalidOperationException("An unlocking credential is missing from this selection.");
        }
    }
}

public sealed record ImportPlan(string PlanId, int Create, int Update, int Unchanged, bool Applied);

// Transport-independent: release/changes commit their audit in the same transaction.
// Portable records contain no principals, roles, grants, sessions or executable paths.
public sealed class VaultTransfer(AccessDbContext db, UserManager<AccessUser> users, IdentitySettings settings, VaultCrypto crypto, IDataProtectionProvider protection)
{
    private async Task Administrator(string actor)
    {
        var user=await users.FindByIdAsync(actor);
        if (user is null || settings.IsAgent(user) || !await settings.IsActiveAsync(user,users) || await users.IsLockedOutAsync(user) ||
            !await users.IsInRoleAsync(user,AccessRoles.Administrator)) throw new UnauthorizedAccessException();
    }
    private async Task<string> StoreId()
    {
        var store=await db.VaultStores.SingleAsync(x=>x.Id==1);
        if (store.StoreId=="uninitialized") store.StoreId=Guid.NewGuid().ToString();
        return store.StoreId;
    }
    private void Audit(string actor,string archiveId,string action) => db.AuditEntries.Add(new() {
        ActorId=actor,SubjectId=archiveId,Action="vault."+action,Outcome="succeeded" });
    private static string Hash(VaultPayload payload) => Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(payload,PortableArchive.Json)));

    public async Task<PortableArchive> Export(string actor, string[] ids, string clusterId, string profile)
    {
        if (ids.Length is 0 or > 128 || ids.Distinct().Count()!=ids.Length) throw new InvalidOperationException("Select explicit records.");
        await using var tx=await db.Database.BeginTransactionAsync();
        await Administrator(actor);
        var records=await db.VaultRecords.Where(x=>ids.Contains(x.Id) && !x.Deleted).ToListAsync();
        if (records.Count!=ids.Length) throw new UnauthorizedAccessException();
        var items=new List<PortableRecord>();
        foreach (var record in records.OrderBy(x=>x.Id))
            items.Add(new(record.Id,record.Revision,crypto.Decrypt(await db.VaultVersions.AsNoTracking().SingleAsync(x=>x.RecordId==record.Id && x.Revision==record.Revision))));
        var archive=new PortableArchive("home-access-secrets",1,Guid.NewGuid().ToString(),await StoreId(),DateTimeOffset.UtcNow,profile,clusterId,items.ToArray());
        archive.Validate(); Audit(actor,archive.ArchiveId,"export");
        foreach (var record in items) Audit(actor,archive.ArchiveId+":"+record.Id,"export.record");
        await db.SaveChangesAsync(); await tx.CommitAsync(); return archive;
    }

    public async Task<ImportPlan> Import(string actor, PortableArchive archive, bool allowUpdates, string? approvedPlan = null)
    {
        archive.Validate();
        await using var tx=await db.Database.BeginTransactionAsync();
        await Administrator(actor);
        var localStore=await StoreId();
        if (archive.SourceVaultId==localStore) throw new InvalidOperationException("Import is for migration into another vault, not in-place backup rollback.");
        var receipts=await db.VaultImportReceipts.Where(x=>x.SourceVaultId==archive.SourceVaultId).ToListAsync();
        var targets=archive.Records.ToDictionary(x=>x.Id,x=>receipts.SingleOrDefault(r=>r.SourceRecordId==x.Id)?.RecordId ?? Guid.NewGuid().ToString());
        var actions=new List<(PortableRecord Source,VaultPayload Payload,VaultRecord? Record,VaultImportReceipt? Receipt,bool Unchanged)>();
        var state=new StringBuilder();
        foreach (var source in archive.Records.OrderBy(x=>x.Id))
        {
            var receipt=receipts.SingleOrDefault(x=>x.SourceRecordId==source.Id);
            var record=receipt is null ? null : await db.VaultRecords.SingleAsync(x=>x.Id==receipt.RecordId);
            if (record is not null && (record.Deleted || record.Revision!=receipt!.LocalRevision))
                throw new InvalidOperationException("An imported record changed locally; reconcile it explicitly before import.");
            var payload=source.Payload.Material?.UnlockRecordId is { } dependency
                ? source.Payload with { Material=source.Payload.Material with { UnlockRecordId=targets[dependency] } } : source.Payload;
            var unchanged=receipt is not null && receipt.SourceRevision==source.Revision &&
                Hash(crypto.Decrypt(await db.VaultVersions.AsNoTracking().SingleAsync(x=>x.RecordId==record!.Id && x.Revision==record.Revision)))==Hash(payload);
            if (receipt is not null && !unchanged && (!allowUpdates || source.Revision<=receipt.SourceRevision))
                throw new InvalidOperationException("Import would replace a record or regress its source revision.");
            actions.Add((source,payload,record,receipt,unchanged));
            state.Append(source.Id).Append(':').Append(record?.Revision??0).Append(':').Append(receipt?.SourceRevision??0).Append(';');
        }
        // Include archive bytes, destination state and actor; do not persist plaintext plans.
        var fingerprint=Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            JsonSerializer.Serialize(archive,PortableArchive.Json)+localStore+actor+allowUpdates+state)));
        var protector=protection.CreateProtector("HomeAccess.ImportPlan.v1").ToTimeLimitedDataProtector();
        var planId=protector.Protect(fingerprint,TimeSpan.FromMinutes(5));
        if (approvedPlan is not null)
        {
            try { if (protector.Unprotect(approvedPlan)!=fingerprint) throw new InvalidOperationException("Import preview changed. Preview again."); }
            catch (CryptographicException) { throw new InvalidOperationException("Import preview expired or is invalid. Preview again."); }
        }
        if (approvedPlan is not null)
        {
            foreach (var item in actions.Where(x=>!x.Unchanged))
            {
                var record=item.Record??new VaultRecord { Id=targets[item.Source.Id],OwnerId=actor };
                if (item.Record is null) db.VaultRecords.Add(record);
                record.Revision++; record.UpdatedAt=DateTimeOffset.UtcNow;
                db.VaultVersions.Add(crypto.Encrypt(record.Id,record.Revision,actor,item.Payload));
                var receipt=item.Receipt??new VaultImportReceipt { SourceVaultId=archive.SourceVaultId,SourceRecordId=item.Source.Id,
                    RecordId=record.Id };
                if (item.Receipt is null) db.VaultImportReceipts.Add(receipt);
                receipt.SourceRevision=item.Source.Revision;receipt.LocalRevision=record.Revision;
            }
        }
        Audit(actor,archive.ArchiveId,approvedPlan is null?"import.preview":"import");
        await db.SaveChangesAsync(); await tx.CommitAsync();
        return new(planId,actions.Count(x=>x.Record is null),actions.Count(x=>x.Record is not null&&!x.Unchanged),actions.Count(x=>x.Unchanged),approvedPlan is not null);
    }
}
