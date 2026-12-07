from pathlib import Path

from my_agent_crew.tools.shell import CA_BUNDLE_ENV, run_shell, shell_env


async def test_the_command_trusts_the_same_ca_bundle_as_the_server(tmp_path: Path, monkeypatch):
    """A host that intercepts TLS names its CA in these variables; a command that does not see
    them fails every HTTPS call there (curl exit 60, requests SSLError) while the server's own
    calls pass."""
    bundle = str(tmp_path / "bundle.pem")
    for name in CA_BUNDLE_ENV:
        monkeypatch.setenv(name, bundle)
    env = shell_env()
    assert {env[name] for name in CA_BUNDLE_ENV} == {bundle}
    code, output = await run_shell("echo $REQUESTS_CA_BUNDLE", tmp_path, timeout_s=10)
    assert code == 0
    assert bundle in output


async def test_without_a_bundle_the_command_keeps_the_system_roots(monkeypatch):
    for name in CA_BUNDLE_ENV:
        monkeypatch.delenv(name, raising=False)
    assert not set(CA_BUNDLE_ENV) & set(shell_env())
