using HomeAccess.Identity;
using Microsoft.AspNetCore.Identity.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore;

namespace HomeAccess.Persistence;

public sealed class AccessDbContext(DbContextOptions<AccessDbContext> options)
    : IdentityDbContext<AccessUser>(options)
{
    protected override Version SchemaVersion => Microsoft.AspNetCore.Identity.IdentitySchemaVersions.Version3;
    public DbSet<AuditEntry> AuditEntries => Set<AuditEntry>();
    public DbSet<AccountLeaseChange> AccountLeaseChanges => Set<AccountLeaseChange>();
    public DbSet<HomeAccess.Vault.VaultRecord> VaultRecords => Set<HomeAccess.Vault.VaultRecord>();
    public DbSet<HomeAccess.Vault.VaultVersion> VaultVersions => Set<HomeAccess.Vault.VaultVersion>();
    public DbSet<HomeAccess.Vault.VaultGrant> VaultGrants => Set<HomeAccess.Vault.VaultGrant>();
    public DbSet<HomeAccess.Vault.VaultStore> VaultStores => Set<HomeAccess.Vault.VaultStore>();
    public DbSet<HomeAccess.Vault.VaultImportReceipt> VaultImportReceipts => Set<HomeAccess.Vault.VaultImportReceipt>();

    protected override void OnModelCreating(ModelBuilder builder)
    {
        base.OnModelCreating(builder);
        builder.Entity<AccessUser>().Property(user => user.AccountKind).HasDefaultValue("human");
        builder.Entity<HomeAccess.Vault.VaultRecord>().Property(x => x.Revision).IsConcurrencyToken();
        builder.Entity<HomeAccess.Vault.VaultStore>().HasData(new HomeAccess.Vault.VaultStore { Id = 1, StoreId = "uninitialized" });
        builder.Entity<HomeAccess.Vault.VaultImportReceipt>().HasKey(x => new { x.SourceVaultId, x.SourceRecordId });
        builder.Entity<HomeAccess.Vault.VaultImportReceipt>().Property(x => x.LocalRevision).IsConcurrencyToken();
        builder.Entity<HomeAccess.Vault.VaultImportReceipt>().HasOne<HomeAccess.Vault.VaultRecord>().WithMany().HasForeignKey(x => x.RecordId).OnDelete(DeleteBehavior.Restrict);
        builder.Entity<HomeAccess.Vault.VaultVersion>().HasKey(x => new { x.RecordId, x.Revision });
        builder.Entity<HomeAccess.Vault.VaultGrant>().HasKey(x => new { x.RecordId, x.PrincipalId });
        builder.Entity<HomeAccess.Vault.VaultVersion>().HasOne<HomeAccess.Vault.VaultRecord>().WithMany().HasForeignKey(x => x.RecordId).OnDelete(DeleteBehavior.Restrict);
        builder.Entity<HomeAccess.Vault.VaultGrant>().HasOne<HomeAccess.Vault.VaultRecord>().WithMany().HasForeignKey(x => x.RecordId).OnDelete(DeleteBehavior.Restrict);
        // Converted mutable byte arrays (including framework passkey public keys)
        // require structural snapshots/comparison rather than reference equality.
        foreach (var property in builder.Model.GetEntityTypes().SelectMany(x => x.GetProperties())
            .Where(x => x.ClrType == typeof(byte[]) && x.GetValueComparer() is null))
            property.SetValueComparer(new Microsoft.EntityFrameworkCore.ChangeTracking.ValueComparer<byte[]>(
                (left, right) => left == right || (left != null && right != null && left.SequenceEqual(right)),
                value => value.Aggregate(0, (hash, item) => HashCode.Combine(hash, item)), value => value.ToArray()));
        builder.Entity<AuditEntry>().HasIndex(x => x.OccurredAt);
        builder.Entity<AuditEntry>().Property(x => x.Action).HasMaxLength(64);
        builder.Entity<AuditEntry>().Property(x => x.Outcome).HasMaxLength(32);
    }
}

public sealed class AccountLeaseChange
{
    public long Id { get; set; }
    public required string ActorId { get; set; }
    public required string SubjectId { get; set; }
    public DateTimeOffset ChangedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? PreviousEnd { get; set; }
    public DateTimeOffset? NewEnd { get; set; }
}

public sealed class AuditEntry
{
    public long Id { get; set; }
    public DateTimeOffset OccurredAt { get; set; } = DateTimeOffset.UtcNow;
    public required string ActorId { get; set; }
    public required string SubjectId { get; set; }
    public required string Action { get; set; }
    public required string Outcome { get; set; }
}
