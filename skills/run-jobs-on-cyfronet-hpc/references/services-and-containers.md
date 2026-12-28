# Containers, and servers inside jobs

## Containers

Apptainer is installed on the compute nodes of Ares and Helios (Athena was not
checked). On Ares it is missing from the login node, which does not mean that it is
unavailable. There is no
Docker, but Docker images run directly:

```bash
export APPTAINER_CACHEDIR=$SCRATCH/cache/apptainer
apptainer exec -B "$PLG_GROUPS_STORAGE" docker://python:3.12-slim python script.py
```

- **Group storage is not visible inside a container** unless you bind it as above.
  `$HOME` and `$SCRATCH` are.
- **For many jobs,** pull once inside a job (`apptainer pull image.sif docker://...`),
  keep the file in group storage, and run that.
- **GPUs** need `--nv`. The GH200 nodes of Helios need an ARM image.
- **Build images elsewhere** and push them to a registry.

## Before you start a model server

Cyfronet's LLM Lab (https://llmlab.plgrid.pl) already serves many open models
through an OpenAI-compatible API. It needs a key, which the user creates in a
grant with LLM Lab access. Start your own server only if the model is missing or
too slow for the task.

## A server in a job (database, model server)

The job starts the server, writes down where it runs, and stays alive:

```bash
PORT=$((10000 + SLURM_JOB_ID % 10000))
./start-server --host 0.0.0.0 --port $PORT > server.log 2>&1 &
echo "$(hostname):$PORT" > endpoint-$SLURM_JOB_ID
wait
```

- **Reach it** at that address from other jobs and from the login node. From the
  user's machine: `ssh -N -L 8000:<node>:<port> ares`, then
  `http://127.0.0.1:8000`.
- **Assume that others on the cluster can reach the port.** Set a password or an
  API key if the server offers one.
- **Ready means it answers a request,** not that the job is running.
- **Idle is normal for a server.** No GPU load and a quiet log mean that nobody is
  asking. Send it a request before you decide that it hangs.
- **A new job has a new address.** Clients read the endpoint file again when a
  connection fails. If the server must outlive the time limit, submit the next
  job early and switch the clients once it answers.
- **Stop it when its clients are finished.** An idle GPU is billed like a busy
  one. Cancel the server's job in the same step that collects the results.
