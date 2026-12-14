# Localhost TLS fixture

`localhost-cert.pem` and `localhost-key.pem` are generated on demand and are not committed to the repository. On the first test run, `scripts/localhost_tls.py` creates both files here using `openssl` from `PATH`, and `.gitignore` keeps them untracked. To regenerate them, delete both files and run the tests again.

These files are a self-signed RSA-2048 certificate and private key valid for `localhost` and `127.0.0.1`. They exist only for the local loopback HTTPS server that stands in for model providers during offline tests. They are not service credentials. Never deploy this key or add this certificate to an operating-system or production trust store.

Tests pass an explicit verified TLS context pointing at this fixture certificate. A separate test verifies that environment-level certificate trust variables cannot cause Asclepius to trust the fixture implicitly.
