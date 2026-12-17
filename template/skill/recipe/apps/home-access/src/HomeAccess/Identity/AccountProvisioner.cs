using HomeAccess.Persistence;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;

namespace HomeAccess.Identity;

/// <summary>Controller-only provisioning. No HTTP endpoint can bootstrap administration.</summary>
public sealed class AccountProvisioner(AccessDbContext db, UserManager<AccessUser> users,
    RoleManager<IdentityRole> roles, OpenIddict.Abstractions.IOpenIddictTokenManager tokens, IdentitySettings settings)
{
    public async Task<AccessUser> EnrollHouseholdAsync(string actorId, string username, string password, string kind = "human", DateTimeOffset? lease = null)
    {
        var actor = await users.FindByIdAsync(actorId);
        if (actor is null || settings.IsAgent(actor) || !await settings.IsActiveAsync(actor, users) ||
            await users.IsLockedOutAsync(actor) || !await users.IsInRoleAsync(actor, AccessRoles.Administrator))
            throw new UnauthorizedAccessException();
        // CreateCore commits the account, role and audit together; no HTTP caller
        // can choose an administrator role or a pre-existing subject.
        if (kind is not ("human" or "agent") || (kind == "agent" && lease is null)) throw new InvalidOperationException("Agents require an explicit lease.");
        ValidateLease(lease);
        return await CreateCoreAsync(Guid.NewGuid().ToString(), username, password, false, AccessRoles.Household, actorId, kind, lease);
    }

    private static void ValidateLease(DateTimeOffset? lease)
    {
        if (lease is { } end && (end <= DateTimeOffset.UtcNow || end > DateTimeOffset.UtcNow.AddDays(3650)))
            throw new InvalidOperationException("Lease must end in the future, within 3650 days.");
    }

    public async Task SetLeaseAsync(string actorId, string subjectId, DateTimeOffset? lease)
    {
        ValidateLease(lease);
        await using var tx = await db.Database.BeginTransactionAsync();
        var actor = await users.FindByIdAsync(actorId);
        if (actor is null || settings.IsAgent(actor) || !await settings.IsActiveAsync(actor, users) || await users.IsLockedOutAsync(actor) || !await users.IsInRoleAsync(actor, AccessRoles.Administrator))
            throw new UnauthorizedAccessException();
        var user = await users.FindByIdAsync(subjectId) ?? throw new InvalidOperationException("Unknown account.");
        if (!user.Enabled) throw new InvalidOperationException("Enable the account separately before renewing its lease.");
        var agent = settings.IsAgent(user);
        if (agent && lease is null) throw new InvalidOperationException("Agent leases must have an end date.");
        if (lease is not null && !agent && await users.IsInRoleAsync(user, AccessRoles.Administrator))
        {
            var alternatives = await users.GetUsersInRoleAsync(AccessRoles.Administrator);
            var recoveryExists = false;
            foreach (var alternative in alternatives)
                if (alternative.Id != user.Id && alternative.Enabled && !settings.IsAgent(alternative) &&
                    settings.LeaseEnd(alternative) is null && await settings.IsActiveAsync(alternative, users) &&
                    !await users.IsLockedOutAsync(alternative)) recoveryExists = true;
            if (!recoveryExists)
                throw new InvalidOperationException("Keep a permanent human recovery administrator.");
        }
        var previousEnd = settings.LeaseEnd(user);
        user.LeaseExpiresAt = lease?.ToUniversalTime();
        if (agent)
        {
            user.AccountKind = "agent";
            var claims = (await users.GetClaimsAsync(user)).Where(x => x.Type is "ha:kind" or "ha:expires").ToArray();
            Ensure(await users.RemoveClaimsAsync(user, claims));
            Ensure(await users.AddClaimsAsync(user, [new("ha:kind", "agent"), new("ha:expires", user.LeaseExpiresAt!.Value.ToString("O"))]));
        }
        Ensure(await users.UpdateSecurityStampAsync(user));
        await foreach (var token in tokens.FindBySubjectAsync(subjectId))
            if (!await tokens.TryRevokeAsync(token)) throw new InvalidOperationException("Lease revocation failed.");
        db.AuditEntries.Add(new() { ActorId = actorId, SubjectId = subjectId, Action = "account.lease", Outcome = "succeeded" });
        db.AccountLeaseChanges.Add(new() { ActorId = actorId, SubjectId = subjectId, PreviousEnd = previousEnd, NewEnd = user.LeaseExpiresAt });
        await db.SaveChangesAsync(); await tx.CommitAsync();
    }

    public async Task ChangePasswordAsync(string subjectId, string currentPassword, string newPassword)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        var user = await users.FindByIdAsync(subjectId);
        if (user is null || settings.IsAgent(user) || !await settings.IsActiveAsync(user, users) || await users.IsLockedOutAsync(user))
            throw new UnauthorizedAccessException();
        Ensure(await users.ChangePasswordAsync(user, currentPassword, newPassword));
        Ensure(await users.UpdateSecurityStampAsync(user));
        await foreach (var token in tokens.FindBySubjectAsync(subjectId))
            if (!await tokens.TryRevokeAsync(token)) throw new InvalidOperationException("Token revocation failed.");
        db.AuditEntries.Add(new() { ActorId = subjectId, SubjectId = subjectId, Action = "password.change", Outcome = "succeeded" });
        await db.SaveChangesAsync();
        await tx.CommitAsync();
    }
    public async Task<AccessUser> CreateAsync(string id, string username, string password, bool bootstrapOperator)
        => await CreateCoreAsync(id, username, password, bootstrapOperator,
            bootstrapOperator ? AccessRoles.Administrator : AccessRoles.Household);

    public async Task<AccessUser> CreateAdditionalAdministratorAsync(string id, string username, string password)
    {
        if (!(await users.GetUsersInRoleAsync(AccessRoles.Administrator)).Any())
            throw new InvalidOperationException("Bootstrap the explicit operator first.");
        return await CreateCoreAsync(id, username, password, false, AccessRoles.Administrator);
    }

    private async Task<AccessUser> CreateCoreAsync(string id, string username, string password, bool bootstrapOperator, string role, string actorId = "local-controller", string kind = "human", DateTimeOffset? lease = null)
    {
        if (!Guid.TryParseExact(id, "D", out _))
            throw new InvalidOperationException("An explicit UUID subject is required.");
        await using var transaction = await db.Database.BeginTransactionAsync();
        if (actorId != "local-controller")
        {
            var actor = await db.Users.AsNoTracking().SingleOrDefaultAsync(x => x.Id == actorId);
            if (bootstrapOperator || role != AccessRoles.Household || actor is null || settings.IsAgent(actor) ||
                !await settings.IsActiveAsync(actor, users) || await users.IsLockedOutAsync(actor) ||
                !await users.IsInRoleAsync(actor, AccessRoles.Administrator)) throw new UnauthorizedAccessException();
        }
        if (bootstrapOperator && await db.UserRoles.Join(db.Roles, x => x.RoleId, x => x.Id,
                (membership, role) => role.Name).AnyAsync(name => name == AccessRoles.Administrator))
            throw new InvalidOperationException("An operator already exists; bootstrap cannot be repeated.");
        var user = new AccessUser { Id = id, UserName = username, AccountKind = kind,
            LeaseExpiresAt = lease?.ToUniversalTime() };
        Ensure(await users.CreateAsync(user, password));
        if (!await roles.RoleExistsAsync(role)) Ensure(await roles.CreateAsync(new IdentityRole(role)));
        Ensure(await users.AddToRoleAsync(user, role));
        if (settings.IsAgent(user)) Ensure(await users.AddClaimsAsync(user,[new("ha:kind","agent"),new("ha:expires",settings.LeaseEnd(user)!.Value.ToString("O"))]));
        db.AuditEntries.Add(new() { ActorId = actorId, SubjectId = id,
            Action = bootstrapOperator ? "operator.bootstrap" : role == AccessRoles.Administrator ? "administrator.enroll" : "household.enroll", Outcome = "succeeded" });
        await db.SaveChangesAsync();
        await transaction.CommitAsync();
        return user;
    }

    public async Task RecoverOperatorAsync(string id, string username, string password)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        var user = await users.FindByIdAsync(id);
        if (user is null || user.UserName != username || !await users.IsInRoleAsync(user, AccessRoles.Administrator))
            throw new InvalidOperationException("Exact administrator subject and username required for recovery.");
        Ensure(await users.ResetPasswordAsync(user, await users.GeneratePasswordResetTokenAsync(user), password));
        foreach (var passkey in await users.GetPasskeysAsync(user)) Ensure(await users.RemovePasskeyAsync(user, passkey.CredentialId));
        user.Enabled = true;
        Ensure(await users.SetLockoutEndDateAsync(user, null));
        Ensure(await users.ResetAccessFailedCountAsync(user));
        Ensure(await users.UpdateSecurityStampAsync(user));
        await foreach (var token in tokens.FindBySubjectAsync(id))
            if (!await tokens.TryRevokeAsync(token)) throw new InvalidOperationException("Recovery revocation failed.");
        db.AuditEntries.Add(new() { ActorId = "local-controller", SubjectId = id, Action = "operator.recover", Outcome = "succeeded" });
        await db.SaveChangesAsync();
        await tx.CommitAsync();
    }

    public async Task SetEnabledAsync(string actorId, string subjectId, bool enabled)
    {
        await using var transaction = await db.Database.BeginTransactionAsync();
        var actor = await users.FindByIdAsync(actorId);
        if (actor is null || !await settings.IsActiveAsync(actor,users) || await users.IsLockedOutAsync(actor) || !await users.IsInRoleAsync(actor, AccessRoles.Administrator))
            throw new UnauthorizedAccessException();
        var user = await users.FindByIdAsync(subjectId) ?? throw new InvalidOperationException("Unknown subject.");
        if (!enabled && await users.IsInRoleAsync(user, AccessRoles.Administrator))
        {
            var admins = await users.GetUsersInRoleAsync(AccessRoles.Administrator);
            var alternatives = 0;
            foreach (var administrator in admins)
                if (administrator.Id != subjectId && await settings.IsActiveAsync(administrator,users) &&
                    (settings.IsAgent(user) || !settings.IsAgent(administrator))) alternatives++;
            if (alternatives == 0)
                throw new InvalidOperationException("Cannot disable the final active administrator.");
        }
        user.Enabled = enabled;
        Ensure(await users.UpdateSecurityStampAsync(user));
        await foreach (var token in tokens.FindBySubjectAsync(subjectId))
            if (!await tokens.TryRevokeAsync(token)) throw new InvalidOperationException("Token revocation failed; account change rolled back.");
        db.AuditEntries.Add(new() { ActorId = actorId, SubjectId = subjectId,
            Action = enabled ? "account.enable" : "account.disable", Outcome = "succeeded" });
        await db.SaveChangesAsync();
        await transaction.CommitAsync();
    }

    private static void Ensure(IdentityResult result)
    {
        // Codes are safe; never echo passwords/user data or provider exception contents.
        if (!result.Succeeded) throw new InvalidOperationException(string.Join(", ", result.Errors.Select(x => x.Code)));
    }
}
