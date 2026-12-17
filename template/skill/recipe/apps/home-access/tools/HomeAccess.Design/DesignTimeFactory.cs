using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using Microsoft.Extensions.DependencyInjection;

namespace HomeAccess.Persistence;

// EF design-time commands never need an operator account, key file or live database.
public sealed class DesignTimeFactory : IDesignTimeDbContextFactory<AccessDbContext>
{
    public AccessDbContext CreateDbContext(string[] args)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.Configure<Microsoft.AspNetCore.Identity.IdentityOptions>(options =>
            options.Stores.SchemaVersion = Microsoft.AspNetCore.Identity.IdentitySchemaVersions.Version3);
        services.AddDbContext<AccessDbContext>(options => options.UseSqlite("Data Source=:memory:").UseOpenIddict());
        return services.BuildServiceProvider().GetRequiredService<AccessDbContext>();
    }
}
