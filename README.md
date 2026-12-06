# Redis broker connection refused on Windows

The Celery worker uses the Redis URL configured by `BROKER_URL` in `.env`. If
the worker reports `Error 10061` connecting to `localhost:6379`, no Redis
server is reachable at that address from Windows. Redis may be stopped, not
installed, or running inside WSL where Windows `localhost` forwarding is not
working. A successful ping to `localhost` does not confirm that Redis is
listening; the TCP connection test must succeed.

## Start Redis in WSL

From PowerShell, start the Redis service in the Ubuntu distribution:

```powershell
wsl -d Ubuntu-24.04 -- sudo service redis-server start
wsl -d Ubuntu-24.04 -- redis-cli ping
```

If Redis is not installed yet, install it from PowerShell:

```powershell
wsl -d Ubuntu-24.04 -- sudo apt update
wsl -d Ubuntu-24.04 -- sudo apt install -y redis-server
wsl -d Ubuntu-24.04 -- sudo service redis-server start
wsl -d Ubuntu-24.04 -- redis-cli ping
```

The Redis check should print `PONG`. If it does not, inspect the service and
confirm that it is listening on port 6379:

```powershell
wsl -d Ubuntu-24.04 -- sh -lc "sudo service redis-server status; ss -ltnp | grep 6379"
```

## Connect the Windows worker to WSL Redis

If Redis is running in WSL but `Test-NetConnection localhost -Port 6379`
reports `TcpTestSucceeded: False`, test the WSL IP instead:

```powershell
$wslIp = (wsl -d Ubuntu-24.04 hostname -I).Trim().Split(' ')[0]
Test-NetConnection $wslIp -Port 6379
```

When this reports `TcpTestSucceeded: True`, edit `.env` and replace only the
host in `BROKER_URL` with the displayed WSL IP. Preserve the existing Redis
credentials, port, and database number. For example, a URL shaped like
`redis://:password@localhost:6379/0` should use
`redis://:password@<WSL-IP>:6379/0`. Do not commit or share the real credentials.

The WSL IP can change after WSL or Windows restarts. If the worker later cannot
connect again, re-read the IP and repeat the TCP test before updating `.env`.
Once the connection test succeeds, restart the worker from the project
directory:

```powershell
uv run poe worker
```
