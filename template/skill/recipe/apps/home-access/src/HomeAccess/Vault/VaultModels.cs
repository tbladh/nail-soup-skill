namespace HomeAccess.Vault;

public sealed class VaultRecord
{
    public string Id { get; set; } = Guid.NewGuid().ToString();
    public required string OwnerId { get; set; }
    public int Revision { get; set; }
    public bool Deleted { get; set; }
    public DateTimeOffset UpdatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class VaultVersion
{
    public required string RecordId { get; set; }
    public int Revision { get; set; }
    public required string ActorId { get; set; }
    public string KeyId { get; set; } = "v1";
    public required byte[] WrappedKey { get; set; }
    public required byte[] Nonce { get; set; }
    public required byte[] Tag { get; set; }
    public required byte[] Ciphertext { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class VaultGrant
{
    public required string RecordId { get; set; }
    public required string PrincipalId { get; set; }
    public bool CanEdit { get; set; }
}

public sealed record VaultMaterial(string Data, string Name, string Format, string? UnlockRecordId = null);
public sealed record VaultContext(string ClusterId, string Purpose);

public sealed record VaultPayload(string Kind, string Title, string Username, string Password, string Note, string Url,
    VaultMaterial? Material = null, VaultContext? Context = null, string? CustodyReference = null)
{
    public void Validate()
    {
        if (Title is null || Username is null || Password is null || Note is null || Url is null)
            throw new InvalidOperationException("Record fields cannot be null.");
        if (Kind is not ("credential" or "token" or "secure-note" or "key-material" or "secret-file" or "offline-reference") || string.IsNullOrWhiteSpace(Title) || Title.Length > 160 ||
            Username.Length > 256 || Password.Length > 4096 || Note.Length > 32768 || Url.Length > 2048 ||
            (Kind is "credential" or "token" && string.IsNullOrEmpty(Password)) || (Kind == "secure-note" && string.IsNullOrEmpty(Note)) ||
            (Url.Length > 0 && (!Uri.TryCreate(Url, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https") || !string.IsNullOrEmpty(uri.UserInfo))))
            throw new InvalidOperationException("Check the required fields, supported website address and length limits.");
        if (Kind != "credential" && (Username.Length > 0 || Url.Length > 0) ||
            Kind is not ("credential" or "token") && Password.Length > 0 ||
            Kind is not ("key-material" or "secret-file") && Material is not null)
            throw new InvalidOperationException("Fields do not match the record type.");
        if (Context is not null && (string.IsNullOrWhiteSpace(Context.ClusterId) || Context.ClusterId.Length > 128 || Context.Purpose.Length > 512))
            throw new InvalidOperationException("Check cluster and purpose metadata.");
        if (Kind == "offline-reference")
        {
            if (string.IsNullOrWhiteSpace(CustodyReference) || CustodyReference.Length > 512 || Note.Length > 0)
                throw new InvalidOperationException("Offline custody stores a reference, never a secret payload.");
        }
        else if (CustodyReference is not null) throw new InvalidOperationException("Only offline references specify external custody.");
        if (Kind is "key-material" or "secret-file")
        {
            if (Material is null || Material.Data.Length > 87384 || !ValidName(Material.Name) ||
                Material.Format is not ("raw" or "utf8" or "pem" or "openssh" or "der" or "json") ||
                Material.UnlockRecordId is not null && !Guid.TryParseExact(Material.UnlockRecordId, "D", out _))
                throw new InvalidOperationException("Check material encoding, name and dependency.");
            try
            {
                var bytes = Convert.FromBase64String(Material.Data);
                if (bytes.Length is 0 or > 65536 || Convert.ToBase64String(bytes) != Material.Data)
                    throw new InvalidOperationException("Material must use bounded canonical base64.");
            }
            catch (FormatException) { throw new InvalidOperationException("Material must use bounded canonical base64."); }
        }
    }

    private static bool ValidName(string name) => name.Length is > 0 and <= 100 && name is not ("." or "..") &&
        name.All(c => char.IsAsciiLetterOrDigit(c) || c is '.' or '_' or '-');
}

public sealed class VaultStore
{
    public int Id { get; set; } = 1;
    public string StoreId { get; set; } = Guid.NewGuid().ToString();
}

public sealed class VaultImportReceipt
{
    public required string SourceVaultId { get; set; }
    public required string SourceRecordId { get; set; }
    public required string RecordId { get; set; }
    public int SourceRevision { get; set; }
    public int LocalRevision { get; set; }
}
