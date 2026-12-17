"""Site-scoped service credentials. See the owning README for commands."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "controller"))
from service_access import main

if __name__ == "__main__":
    main('observability', {'grafana': ('operator_password', 'grafana'), 'grafana-admin': ('admin_password', 'grafana')})
