using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using HomeAccess.Identity;

namespace HomeAccess.Vault;

/// <summary>Framework RSA-OAEP-SHA256 key wrapping and AES-256-GCM record encryption.</summary>
public sealed class VaultCrypto(IdentitySettings settings)
{
    private string DirectoryPath => Path.Combine(settings.DataDirectory, "vault-keys");
    private string KeyPath => Path.Combine(DirectoryPath, "wrap-v1.key");
    public bool HasState => Directory.Exists(DirectoryPath);

    public void Initialize(bool hasRecords)
    {
        PrivateState.VerifyDirectory(settings.DataDirectory);
        if (!File.Exists(KeyPath))
        {
            if (hasRecords) throw new InvalidOperationException("Vault key missing. Restore the matching key; do not generate a replacement.");
            PrivateState.ProtectDirectory(DirectoryPath);
            using var rsa = RSA.Create(3072);
            using var stream = new FileStream(KeyPath, FileMode.CreateNew, FileAccess.Write, FileShare.None);
            if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(KeyPath, UnixFileMode.UserRead | UnixFileMode.UserWrite);
            var bytes = rsa.ExportPkcs8PrivateKey();
            try { stream.Write(bytes); stream.Flush(true); }
            finally { CryptographicOperations.ZeroMemory(bytes); }
        }
        using var key = Load();
        var canary = Path.Combine(DirectoryPath, "canary.json");
        if (!File.Exists(canary))
        {
            if (hasRecords) throw new InvalidOperationException("Vault recovery canary missing; restore complete key custody.");
            var encrypted = Encrypt("recovery", 1, "controller", new("secure-note", "Recovery", "", "", "HomeAccess.Vault.v1", ""));
            File.WriteAllText(canary, JsonSerializer.Serialize(encrypted));
            if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(canary, UnixFileMode.UserRead | UnixFileMode.UserWrite);
        }
        VerifyCanary();
    }

    private RSA Load()
    {
        PrivateState.VerifyDirectory(DirectoryPath);
        var file = new FileInfo(KeyPath);
        if (!file.Exists || file.LinkTarget is not null || (!OperatingSystem.IsWindows() &&
            (File.GetUnixFileMode(KeyPath) & (UnixFileMode.GroupRead | UnixFileMode.GroupWrite | UnixFileMode.GroupExecute | UnixFileMode.OtherRead | UnixFileMode.OtherWrite | UnixFileMode.OtherExecute)) != 0))
            throw new InvalidOperationException("Protected vault key unavailable.");
        var bytes = File.ReadAllBytes(KeyPath);
        var rsa = RSA.Create();
        try { rsa.ImportPkcs8PrivateKey(bytes, out var used); if (used != bytes.Length) throw new CryptographicException(); return rsa; }
        catch { rsa.Dispose(); throw; }
        finally { CryptographicOperations.ZeroMemory(bytes); }
    }

    private static byte[] Binding(string id, int revision) => Encoding.UTF8.GetBytes($"HomeAccess.Vault.v1|{id}|{revision}|v1");

    public VaultVersion Encrypt(string id, int revision, string actor, VaultPayload payload)
    {
        using var rsa = Load();
        var key = RandomNumberGenerator.GetBytes(32);
        var plaintext = JsonSerializer.SerializeToUtf8Bytes(payload);
        try
        {
            var version = new VaultVersion { RecordId = id, Revision = revision, ActorId = actor,
                WrappedKey = rsa.Encrypt(key, RSAEncryptionPadding.OaepSHA256), Nonce = RandomNumberGenerator.GetBytes(12),
                Tag = new byte[16], Ciphertext = new byte[plaintext.Length] };
            using var aes = new AesGcm(key, 16);
            aes.Encrypt(version.Nonce, plaintext, version.Ciphertext, version.Tag, Binding(id, revision));
            return version;
        }
        finally { CryptographicOperations.ZeroMemory(key); CryptographicOperations.ZeroMemory(plaintext); }
    }

    public VaultPayload Decrypt(VaultVersion version)
    {
        if (version.KeyId != "v1") throw new CryptographicException("Unknown vault key version.");
        using var rsa = Load();
        var key = rsa.Decrypt(version.WrappedKey, RSAEncryptionPadding.OaepSHA256);
        var plaintext = new byte[version.Ciphertext.Length];
        try
        {
            using var aes = new AesGcm(key, 16);
            aes.Decrypt(version.Nonce, version.Ciphertext, version.Tag, plaintext, Binding(version.RecordId, version.Revision));
            return JsonSerializer.Deserialize<VaultPayload>(plaintext) ?? throw new CryptographicException();
        }
        finally { CryptographicOperations.ZeroMemory(key); CryptographicOperations.ZeroMemory(plaintext); }
    }

    public void VerifyCanary()
    {
        var envelope = JsonSerializer.Deserialize<VaultVersion>(File.ReadAllText(Path.Combine(DirectoryPath, "canary.json")))!;
        if (envelope.RecordId != "recovery" || envelope.Revision != 1 || Decrypt(envelope).Note != "HomeAccess.Vault.v1")
            throw new CryptographicException("Vault recovery verification failed.");
    }
}
