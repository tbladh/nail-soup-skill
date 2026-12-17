using HomeAccess.Identity;
using HomeAccess.Persistence;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;

namespace HomeAccess.Vault;

public sealed class VaultService(AccessDbContext db, UserManager<AccessUser> users, IdentitySettings settings, VaultCrypto crypto)
{
    private async Task<bool> Administrator(string actor) => await users.IsInRoleAsync((await users.FindByIdAsync(actor))!, AccessRoles.Administrator);
    private async Task Human(string actor)
    {
        var user = await users.FindByIdAsync(actor);
        if (user is null || settings.IsAgent(user) || !await settings.IsActiveAsync(user, users) || await users.IsLockedOutAsync(user))
            throw new UnauthorizedAccessException();
    }
    private void Audit(string actor, string id, string operation) => db.AuditEntries.Add(new() {
        ActorId = actor, SubjectId = id, Action = "vault." + operation, Outcome = "succeeded" });

    private async Task<VaultRecord> Authorize(string actor, string id, bool edit = false, bool manage = false)
    {
        await Human(actor);
        var record = await db.VaultRecords.SingleOrDefaultAsync(x => x.Id == id) ?? throw new UnauthorizedAccessException();
        if (record.OwnerId == actor || await Administrator(actor)) return record;
        var grant = await db.VaultGrants.SingleOrDefaultAsync(x => x.RecordId == id && x.PrincipalId == actor);
        if (manage || grant is null || (edit && !grant.CanEdit)) throw new UnauthorizedAccessException();
        return record;
    }

    public async Task<object> List(string actor)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        await Human(actor);
        var admin = await Administrator(actor);
        var grants = await db.VaultGrants.Where(x => x.PrincipalId == actor).Select(x => x.RecordId).ToListAsync();
        var records = await db.VaultRecords.Where(x => admin || x.OwnerId == actor || grants.Contains(x.Id)).ToListAsync();
        var items = new List<object>();
        foreach (var record in records)
        {
            var payload = crypto.Decrypt(await db.VaultVersions.AsNoTracking().SingleAsync(x => x.RecordId == record.Id && x.Revision == record.Revision));
            var edit = admin || record.OwnerId == actor || await db.VaultGrants.AnyAsync(x => x.RecordId == record.Id && x.PrincipalId == actor && x.CanEdit);
            items.Add(new { record.Id, record.Revision, record.Deleted, record.UpdatedAt,
                payload.Kind, payload.Title, payload.Username, canEdit = edit, canManage = admin || record.OwnerId == actor });
        }
        Audit(actor, "catalogue", "list");
        await db.SaveChangesAsync(); await tx.CommitAsync();
        return items;
    }

    public async Task<VaultPayload> Reveal(string actor, string id)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        var record = await Authorize(actor, id);
        if (record.Deleted) throw new InvalidOperationException("Restore this item before revealing it.");
        var payload = crypto.Decrypt(await db.VaultVersions.SingleAsync(x => x.RecordId == id && x.Revision == record.Revision));
        Audit(actor, id, "reveal"); await db.SaveChangesAsync(); await tx.CommitAsync();
        return payload;
    }

    public async Task<string> Save(string actor, string? id, int revision, VaultPayload payload)
    {
        if (payload.Kind == "secure-note") payload = payload with { Username = "", Password = "", Url = "" };
        payload.Validate();
        await using var tx = await db.Database.BeginTransactionAsync();
        await Human(actor);
        VaultRecord record;
        if (id is null)
        {
            if (revision != 0) throw new InvalidOperationException("Unexpected item version.");
            record = new() { OwnerId = actor }; db.VaultRecords.Add(record);
        }
        else
        {
            record = await Authorize(actor, id, edit: true);
            if (record.Deleted || record.Revision != revision) throw new InvalidOperationException("Item changed. Reload before editing.");
        }
        record.Revision++; record.UpdatedAt = DateTimeOffset.UtcNow;
        db.VaultVersions.Add(crypto.Encrypt(record.Id, record.Revision, actor, payload));
        Audit(actor, record.Id, id is null ? "create" : "update");
        await db.SaveChangesAsync(); await tx.CommitAsync(); return record.Id;
    }

    public async Task Delete(string actor, string id, int revision, bool deleted)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        var record = await Authorize(actor, id, manage: true);
        if (record.Revision != revision) throw new InvalidOperationException("Item changed. Reload before continuing.");
        // A lifecycle change creates a bound encrypted version too; stale edits cannot undo it.
        var payload = crypto.Decrypt(await db.VaultVersions.SingleAsync(x => x.RecordId == id && x.Revision == revision));
        record.Deleted = deleted; record.Revision++; record.UpdatedAt = DateTimeOffset.UtcNow;
        db.VaultVersions.Add(crypto.Encrypt(id, record.Revision, actor, payload));
        Audit(actor, id, deleted ? "delete" : "restore");
        await db.SaveChangesAsync(); await tx.CommitAsync();
    }

    public async Task Grant(string actor, string id, int revision, string username, string permission)
    {
        if (permission is not ("read" or "edit" or "remove")) throw new InvalidOperationException("Select a supported permission.");
        await using var tx = await db.Database.BeginTransactionAsync();
        var record = await Authorize(actor, id, manage: true);
        if (record.Deleted || record.Revision != revision) throw new InvalidOperationException("Item changed. Reload before sharing.");
        var target = await users.FindByNameAsync(username);
        if (target is null || permission != "remove" && (settings.IsAgent(target) || !await settings.IsActiveAsync(target, users) || await users.IsLockedOutAsync(target)))
            throw new InvalidOperationException("An active human account is required.");
        if (record.OwnerId == target.Id) throw new InvalidOperationException("The owner already manages this item.");
        var grant = await db.VaultGrants.SingleOrDefaultAsync(x => x.RecordId == id && x.PrincipalId == target.Id);
        if (permission == "remove") { if (grant is not null) db.VaultGrants.Remove(grant); }
        else if (grant is null) db.VaultGrants.Add(new() { RecordId = id, PrincipalId = target.Id, CanEdit = permission == "edit" });
        else grant.CanEdit = permission == "edit";
        // Advance the record revision so concurrent grant changes cannot silently overwrite one another.
        var payload = crypto.Decrypt(await db.VaultVersions.SingleAsync(x => x.RecordId == id && x.Revision == revision));
        record.Revision++; record.UpdatedAt = DateTimeOffset.UtcNow;
        db.VaultVersions.Add(crypto.Encrypt(id, record.Revision, actor, payload));
        Audit(actor, id, "grant"); await db.SaveChangesAsync(); await tx.CommitAsync();
    }

    public async Task<object> Grants(string actor, string id)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        await Authorize(actor, id, manage: true);
        var grants = await (from grant in db.VaultGrants join user in db.Users on grant.PrincipalId equals user.Id
            where grant.RecordId == id select new { user.UserName, grant.CanEdit }).ToListAsync();
        Audit(actor, id, "grants.read"); await db.SaveChangesAsync(); await tx.CommitAsync(); return grants;
    }

    public async Task<IReadOnlyList<VaultRecipient>> Recipients(string actor, string id)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        var record = await Authorize(actor, id, manage: true);
        if (record.Deleted) throw new InvalidOperationException("Restore this item before sharing.");
        var granted = await db.VaultGrants.Where(x => x.RecordId == id).Select(x => x.PrincipalId).ToListAsync();
        var recipients = new List<VaultRecipient>();
        foreach (var user in await users.Users.OrderBy(x => x.UserName).ToListAsync())
        {
            if (user.Id == record.OwnerId || user.UserName is null) continue;
            var admin = await users.IsInRoleAsync(user, AccessRoles.Administrator);
            var eligible = !settings.IsAgent(user) && !admin && await settings.IsActiveAsync(user, users) && !await users.IsLockedOutAsync(user);
            if (eligible || granted.Contains(user.Id))
                recipients.Add(new(user.UserName, eligible, eligible ? "Active human account" : admin && !settings.IsAgent(user) ? "Existing grant; administrator access is implicit" : "Existing grant; account currently unavailable"));
        }
        Audit(actor, id, "recipients.read"); await db.SaveChangesAsync(); await tx.CommitAsync();
        return recipients;
    }

    public async Task VerifyState()
    {
        crypto.VerifyCanary();
        await foreach (var version in db.VaultVersions.AsNoTracking().AsAsyncEnumerable()) _ = crypto.Decrypt(version);
    }
}

public sealed record VaultRecipient(string Username, bool CanGrant, string State);
