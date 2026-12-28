# Storage

What each kind is and what it is for, in Cyfronet's own pages:

| Storage | Described at |
|---|---|
| Home, group storage, scratch, object storage (S3), tape archive | https://docs.hpc.cyfronet.pl/environment/storage |
| Memory disk (`-C memfs`) and local disk (`-C localfs`) inside a job | https://docs.hpc.cyfronet.pl/environment/local-storage-features |
| Variables that point to them | https://docs.hpc.cyfronet.pl/environment/variables |
| Object storage: keys, tools, limits | https://guide.s3p.cloud.cyfronet.pl/quickstart_en.html |
| Your quotas, and what is cleaned when | `facts.sh quotas scratch` |

**In short:** work on `$SCRATCH`, and save results to
`$PLG_GROUPS_STORAGE/<group>` while the job is still running. `facts.sh grants` prints
this path for each grant. Use the one of the grant you charge, and check its quota: some groups have very little. It is kept only for a while after the grant
ends.

## Easy to get wrong

- **Save as you go.** A copy step at the end of a job never runs if the job hits
  its time limit. Write heavy output to `$SCRATCH`, and copy each finished
  checkpoint and the logs to group storage during the job.
- **`$HOME` and `$SCRATCH` also limit the number of files.** One Python
  environment or cache can fill `$HOME`. Point caches elsewhere in the job script:
  `export HF_HOME=$SCRATCH/cache/hf PIP_CACHE_DIR=$SCRATCH/cache/pip UV_CACHE_DIR=$SCRATCH/cache/uv`
- **Scratch is cleaned file by file.** An old environment there can lose single
  files. If an import suddenly fails, rebuild it from its lock file.
- **`$TMPDIR` is on the shared scratch on every cluster,** also on Helios, where
  its path starts with `/tmp`. Plain `/tmp` is memory: small on Ares, and not
  meant for job data.
- **For thousands of small files use `-C memfs`,** about 20 times faster than
  scratch. Ask for enough `--mem` to hold them.
- **`-C localfs` is useful only on Athena.** Helios rejects it, and on Ares it is
  tiny.
- **Athena and Ares share group storage;** their `$HOME` and `$SCRATCH` are
  separate. **Helios shares nothing** with them: copy through your own machine or
  object storage.
- **Move large data inside a job,** not over the
  [login node](https://docs.hpc.cyfronet.pl/environment/general-rules).
- **Object storage keys belong to the user.** Never ask for a secret key in the
  conversation; let the user configure the tool.
