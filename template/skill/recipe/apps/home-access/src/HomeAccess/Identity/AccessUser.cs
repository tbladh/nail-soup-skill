using Microsoft.AspNetCore.Identity;

namespace HomeAccess.Identity;

public sealed class AccessUser : IdentityUser
{
    public bool Enabled { get; set; } = true;
    public string AccountKind { get; set; } = "human";
    public DateTimeOffset? LeaseExpiresAt { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public static class AccessRoles
{
    public const string Administrator = "cluster-administrator";
    public const string Household = "household-member";
}
