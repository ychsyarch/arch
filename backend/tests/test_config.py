from sqlalchemy.engine import make_url

from app.config import Settings


def test_mysql_url_uses_configured_tunnel_endpoint(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(
        _env_file=None,
        mysql_host="127.0.0.1",
        mysql_port=3307,
        mysql_database="ych_arch",
        mysql_user="ych_user",
        mysql_password="p@ss:word",
    )

    url = make_url(settings.database_url)

    assert url.drivername == "mysql+pymysql"
    assert url.host == "127.0.0.1"
    assert url.port == 3307
    assert url.database == "ych_arch"
    assert url.username == "ych_user"
    assert url.password == "p@ss:word"
    assert url.query["charset"] == "utf8mb4"
