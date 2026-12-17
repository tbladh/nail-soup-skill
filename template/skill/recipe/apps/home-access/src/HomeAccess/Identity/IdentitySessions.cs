using System.Security.Claims;
using HomeAccess.Persistence;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Identity;

namespace HomeAccess.Identity;

public sealed class IdentitySessions(AccessDbContext db, UserManager<AccessUser> users,
    SignInManager<AccessUser> signIn, IdentitySettings settings)
{
    private static readonly string NonAccountHash = new PasswordHasher<AccessUser>().HashPassword(new(), "non-account timing equalizer");
    public async Task<bool> PasswordAsync(string username, string password)
    {
        await using var tx = await db.Database.BeginTransactionAsync();
        var user = await users.FindByNameAsync(username);
        var allowed = false;
        if (user is not null && await settings.IsActiveAsync(user,users) && !await users.IsLockedOutAsync(user))
            allowed = (await signIn.CheckPasswordSignInAsync(user, password, lockoutOnFailure: true)).Succeeded;
        else _ = users.PasswordHasher.VerifyHashedPassword(new(), NonAccountHash, password);
        db.AuditEntries.Add(new() { ActorId = user?.Id ?? "unknown", SubjectId = user?.Id ?? "unknown",
            Action = "session.password", Outcome = allowed ? "authorized" : "denied" });
        await db.SaveChangesAsync();
        await tx.CommitAsync();
        if (allowed) await IssueAsync(user!, "password");
        return allowed;
    }

    public async Task<bool> PasskeyAsync(string credential)
    {
        PasskeyAssertionResult<AccessUser> result;
        try { result = await signIn.PerformPasskeyAssertionAsync(credential); }
        catch (InvalidOperationException) { return await DenyPasskeyAsync(); }
        catch (ArgumentException) { return await DenyPasskeyAsync(); }
        if (!result.Succeeded || !await settings.IsActiveAsync(result.User,users) || !result.Passkey.IsUserVerified ||
            !await signIn.CanSignInAsync(result.User) || await users.IsLockedOutAsync(result.User)) return await DenyPasskeyAsync();
        await using var tx = await db.Database.BeginTransactionAsync();
        var stored = await users.AddOrUpdatePasskeyAsync(result.User, result.Passkey);
        if (!stored.Succeeded) return false;
        db.AuditEntries.Add(new() { ActorId = result.User.Id, SubjectId = result.User.Id,
            Action = "session.passkey", Outcome = "authorized" });
        await db.SaveChangesAsync();
        await tx.CommitAsync();
        await IssueAsync(result.User, "passkey");
        return true;
    }

    public async Task<bool> AddPasskeyAsync(AccessUser user, string credential)
    {
        if (settings.IsAgent(user)) return false;
        PasskeyAttestationResult result;
        try { result = await signIn.PerformPasskeyAttestationAsync(credential); }
        catch (InvalidOperationException) { return await DenyPasskeyAsync(); }
        catch (ArgumentException) { return await DenyPasskeyAsync(); }
        if (!result.Succeeded || result.UserEntity.Id != user.Id || !result.Passkey.IsUserVerified) return false;
        await using var tx = await db.Database.BeginTransactionAsync();
        if ((await users.GetPasskeysAsync(user)).Count >= 10) return false;
        if (!(await users.AddOrUpdatePasskeyAsync(user, result.Passkey)).Succeeded) return false;
        db.AuditEntries.Add(new() { ActorId = user.Id, SubjectId = user.Id,
            Action = "passkey.enroll", Outcome = "succeeded" });
        await db.SaveChangesAsync();
        await tx.CommitAsync();
        return true;
    }

    private async Task<bool> DenyPasskeyAsync()
    {
        db.AuditEntries.Add(new() { ActorId = "unknown", SubjectId = "unknown", Action = "session.passkey", Outcome = "denied" });
        await db.SaveChangesAsync();
        return false;
    }

    private Task IssueAsync(AccessUser user, string method) => signIn.SignInWithClaimsAsync(user,
        new AuthenticationProperties { IsPersistent = false, ExpiresUtc = DateTimeOffset.UtcNow+settings.BoundLifetime(user,TimeSpan.FromHours(4)) }, [
            new Claim("ha:method", method),
            new Claim("ha:kind", settings.IsAgent(user) ? "agent" : "human"),
            new Claim("auth_time", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString())]);

    public static bool IsFresh(ClaimsPrincipal principal)
    {
        return long.TryParse(principal.FindFirstValue("auth_time"), out var seconds) &&
            seconds <= DateTimeOffset.UtcNow.ToUnixTimeSeconds() &&
            DateTimeOffset.UtcNow.ToUnixTimeSeconds()-seconds <= 300;
    }
}
