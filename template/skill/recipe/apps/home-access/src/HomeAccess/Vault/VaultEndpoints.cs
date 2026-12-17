using System.Security.Claims;
using System.Text.Json;
using HomeAccess.Identity;
using Microsoft.AspNetCore.Antiforgery;
using Microsoft.EntityFrameworkCore;

namespace HomeAccess.Vault;

public static class VaultEndpoints
{
    public static void MapVault(this WebApplication app)
    {
        var routes = app.MapGroup("").RequireAuthorization().RequireRateLimiting("vault");
        routes.MapGet("/vault", (HttpContext http, IAntiforgery csrf) => http.User.FindFirstValue("ha:kind") == "agent"
            ? AccountEndpoints.Page(http, csrf, "Human sign-in required", "<p>Sign in with a human account to use the vault. Agents cannot reveal or manage vault records.</p><p><a href=\"/account/login?returnUrl=/vault\">Sign in with a human account</a></p>", 403)
            : AccountEndpoints.Page(http, csrf, "Vault", """
            <div class="page-heading"><p class="eyebrow">CLUSTER SECRETS</p>
            <p>Manage credentials, key material, secret files and notes. Export selected records for controller handoff.</p></div>
            <div class="toolbar"><label class="search-label">Search your items<input id="vault-search" type="search" placeholder="Search title or username" autocomplete="off"></label>
            <button type="button" id="vault-add">Add item</button><button type="button" id="open-generator">Password generator</button>
            <button type="button" id="vault-export-help">Export for controller handoff</button>
            <label class="trash-filter"><input type="checkbox" id="vault-trash">Show deleted items</label></div>
            <p class="notice">Shared household vault: platform administrators can access all items. This is not a private zero-knowledge vault.</p>
            <div id="vault-items" aria-live="polite"><p>Loading your vault…</p></div>
            <dialog id="vault-editor" aria-labelledby="editor-title"><form id="vault-form">
            <div class="dialog-heading"><h2 id="editor-title">Add item</h2><button type="button" data-close aria-label="Close item editor">×</button></div>
            <p class="form-hint">Saving an item does not change the password at its website or service.</p>
            <label for="vault-kind">Item type</label><select id="vault-kind" name="kind"><option value="credential">Login password</option><option value="token">Token / secret value</option><option value="secure-note">Secure note</option><option value="key-material">Key material</option><option value="secret-file">Secret file</option><option value="offline-reference">Offline custody reference</option></select>
            <label>Title<input name="title" required maxlength="160" autocomplete="off" autofocus></label>
            <div data-credential-fields><label>Username<input name="username" maxlength="256" autocomplete="off"></label>
            <label>Password or token<input name="password" type="password" maxlength="4096" autocomplete="new-password"></label>
            <label>Website (optional)<input name="url" type="url" maxlength="2048" placeholder="https://" autocomplete="off"></label></div>
            <label>Secure note / additional notes<textarea name="note" rows="6" maxlength="32768" autocomplete="off" spellcheck="false"></textarea></label>
            <div data-material-fields hidden><label>File (maximum 64 KiB)<input name="file" type="file"></label>
            <label>File name<input name="materialName" maxlength="100" placeholder="controller.key" autocomplete="off"></label>
            <label>Format<select name="materialFormat"><option value="raw">Binary / raw</option><option value="utf8">UTF-8 text</option><option value="pem">PEM</option><option value="openssh">OpenSSH</option><option value="der">DER</option><option value="json">JSON</option></select></label>
            <label>Unlocking credential record ID (optional)<input name="unlockRecordId" autocomplete="off"></label>
            <input name="materialData" type="hidden"><p>Files are encrypted as record contents. Do not upload offline CA signing or sole recovery keys.</p></div>
            <div data-custody-fields hidden><label>Offline custody reference<input name="custodyReference" maxlength="512" autocomplete="off"></label><p>Reference only. Keep the secret material in independently encrypted offline custody.</p></div>
            <label>Cluster identifier (optional)<input name="clusterId" maxlength="128" autocomplete="off"></label>
            <label>Purpose<input name="purpose" maxlength="512" autocomplete="off"></label>
            <p id="editor-error" role="alert"></p><div class="dialog-actions"><button type="button" data-close>Cancel</button><button type="submit">Save item</button></div>
            </form></dialog>
            <dialog id="vault-export" aria-labelledby="export-title"><div class="dialog-heading"><h2 id="export-title">Export for controller handoff</h2><button type="button" data-close aria-label="Close export instructions">×</button></div>
            <p>Use tools/vault-transfer.py on the receiving computer with Python 3 and age. Choose records below. A fresh human administrator login is required.</p>
            <div id="export-selection"></div><label>Cluster identifier<input id="export-cluster" maxlength="128" required></label>
            <button type="button" id="export-command">Prepare command</button><pre id="export-command-text"></pre><button type="button" id="copy-export-command" disabled>Copy command</button><p id="export-error" role="alert"></p>
            <p>Run from recipe/apps/home-access. For a private CA, append --ca /protected/trusted-ca.pem using independently trusted CA material.</p>
            <p>The tool encrypts locally and asks for the archive password in the terminal. The file cannot revoke copied credentials when an agent lease ends. Offline references do not contain their referenced secrets. This exports records, not the identity database or full disaster-recovery state.</p></dialog>
            <dialog id="vault-detail" aria-labelledby="detail-title"><div class="dialog-heading"><h2 id="detail-title">Item</h2>
            <button type="button" data-close aria-label="Close item">×</button></div><div id="detail-content"></div></dialog>
            <dialog id="password-generator" aria-labelledby="generator-title"><div class="dialog-heading"><h2 id="generator-title">Generate a password</h2><button type="button" data-close aria-label="Close generator">×</button></div>
            <p>Generated on this device. Nothing is saved until you save an item or submit a form.</p>
            <label>Length<input id="generator-length" type="number" min="16" max="64" value="24"></label>
            <label>Generated password<input id="generated-password" type="password" readonly autocomplete="off"></label>
            <div class="dialog-actions"><button type="button" id="generate-again">Generate another</button><button type="button" id="copy-generated">Copy password</button></div>
            <p class="form-hint">Your clipboard may be accessible to other applications.</p></dialog>
            <script src="/assets/vault.js" defer></script>
            """)).RequireAuthorization();
        routes.MapGet("/vault/items", (HttpContext http, VaultService vault) => Run(http, () => vault.List(Actor(http)), false)).RequireAuthorization();
        routes.MapPost("/vault/transfer/export", (HttpContext http, VaultTransfer transfer) => Run(http, async () => {
            var form=await http.Request.ReadFormAsync();
            return await transfer.Export(Actor(http),form["ids"].ToString().Split(',',StringSplitOptions.RemoveEmptyEntries),form["clusterId"].ToString(),form["profile"].ToString());
        }));
        routes.MapPost("/vault/transfer/import", (HttpContext http, VaultTransfer transfer) => Run(http, async () => {
            var form=await http.Request.ReadFormAsync();
            var archive=JsonSerializer.Deserialize<PortableArchive>(form["archive"].ToString(),PortableArchive.Json)??throw new InvalidOperationException();
            return await transfer.Import(Actor(http),archive,form["allowUpdates"]=="true",string.IsNullOrEmpty(form["approvedPlan"])?null:form["approvedPlan"].ToString());
        }));
        routes.MapPost("/vault/items", (HttpContext http, VaultService vault) => Run(http, async () => {
            var form = await http.Request.ReadFormAsync();
            return new { id = await vault.Save(Actor(http), null, 0, Payload(form)) };
        })).RequireAuthorization();
        routes.MapPost("/vault/items/{id:guid}/reveal", (string id, HttpContext http, VaultService vault) =>
            Run(http, async () => (object)await vault.Reveal(Actor(http), id))).RequireAuthorization();
        routes.MapPost("/vault/items/{id:guid}/save", (string id, HttpContext http, VaultService vault) => Run(http, async () => {
            var form = await http.Request.ReadFormAsync();
            return new { id = await vault.Save(Actor(http), id, Revision(form), Payload(form)) };
        })).RequireAuthorization();
        routes.MapPost("/vault/items/{id:guid}/lifecycle", (string id, HttpContext http, VaultService vault) => Run(http, async () => {
            var form = await http.Request.ReadFormAsync();
            if (!bool.TryParse(form["deleted"], out var deleted)) throw new InvalidOperationException("Select delete or restore.");
            await vault.Delete(Actor(http), id, Revision(form), deleted); return new { saved = true };
        })).RequireAuthorization();
        routes.MapGet("/vault/items/{id:guid}/grants", (string id, HttpContext http, VaultService vault) =>
            Run(http, () => vault.Grants(Actor(http), id))).RequireAuthorization();
        routes.MapGet("/vault/items/{id:guid}/recipients", (string id, HttpContext http, VaultService vault) =>
            Run(http, async () => (object)await vault.Recipients(Actor(http), id))).RequireAuthorization();
        routes.MapPost("/vault/items/{id:guid}/grants", (string id, HttpContext http, VaultService vault) => Run(http, async () => {
            var form = await http.Request.ReadFormAsync();
            await vault.Grant(Actor(http), id, Revision(form), form["username"].ToString(), form["permission"].ToString());
            return new { saved = true };
        })).RequireAuthorization();
    }

    private static string Actor(HttpContext http) => http.User.FindFirstValue(ClaimTypes.NameIdentifier)!;
    private static int Revision(IFormCollection form) => int.TryParse(form["revision"], out var value) && value > 0 ? value : throw new InvalidOperationException("Reload the item before continuing.");
    private static VaultPayload Payload(IFormCollection form) => new(form["kind"].ToString(), form["title"].ToString(), form["username"].ToString(), form["password"].ToString(), form["note"].ToString(), form["url"].ToString(),
        string.IsNullOrEmpty(form["materialData"])?null:new(form["materialData"].ToString(),form["materialName"].ToString(),form["materialFormat"].ToString(),string.IsNullOrEmpty(form["unlockRecordId"])?null:form["unlockRecordId"].ToString()),
        string.IsNullOrEmpty(form["clusterId"])?null:new(form["clusterId"].ToString(),form["purpose"].ToString()),
        string.IsNullOrEmpty(form["custodyReference"])?null:form["custodyReference"].ToString());
    private static async Task<IResult> Run(HttpContext http, Func<Task<object>> operation, bool fresh = true)
    {
        async Task<IResult> Deny(int status, string message, bool reauthenticate = false)
        {
            var db = http.RequestServices.GetRequiredService<HomeAccess.Persistence.AccessDbContext>();
            db.ChangeTracker.Clear();
            db.AuditEntries.Add(new() { ActorId = Actor(http), SubjectId = http.Request.RouteValues["id"]?.ToString() ?? "catalogue", Action = "vault.denied", Outcome = "denied" });
            await db.SaveChangesAsync();
            return Results.Json(new { error = message, reauthenticate }, statusCode: status);
        }
        if (http.RequestServices.GetRequiredService<IdentitySettings>().IsAgent(Actor(http))) return await Deny(403, "The vault is available to human accounts only.");
        if (fresh && !IdentitySessions.IsFresh(http.User)) return await Deny(403, "Sign in again before revealing or changing vault items.", true);
        try { return Results.Json(await operation()); }
        catch (UnauthorizedAccessException) { return await Deny(404, "Item not available to this account."); }
        catch (DbUpdateConcurrencyException) { return Results.Json(new { error = "Item changed. Reload before continuing." }, statusCode: 409); }
        catch (InvalidOperationException) { return Results.Json(new { error = "Check required fields and permissions, or reload if the item changed." }, statusCode: 409); }
        catch (JsonException) { return Results.Json(new { error = "Unsupported or invalid portable archive." }, statusCode: 400); }
    }
}
