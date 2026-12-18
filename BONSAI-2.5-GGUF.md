# Bonsai 2.5 27B GGUF releases

These are the four Bonsai **2.5** GGUF variants requested for comparison. They are separate from the older Bonsai 2 MLX and GGUF releases already in this repository. Existing launchers still select Bonsai 2; downloading these assets does not silently upgrade those launchers.

Canonical source: https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF

Pinned source revision: `28a7093cc25bc151cc2b284c5570f12ce343fdcf`.

| Variant | Exact bytes | Decimal GB | Release tag |
| --- | ---: | ---: | --- |
| PTQ1_0 | 5,993,834,848 | 5.99 | `bonsai-2.5-27b-ptq1-0-v1` |
| PTQ1_0 with integrated MTP | 6,232,818,944 | 6.23 | `bonsai-2.5-27b-ptq1-0-mtp-v1` |
| PQ2_0 | 7,253,354,848 | 7.25 | `bonsai-2.5-27b-pq2-0-v1` |
| Q2_0 | 7,673,194,848 | 7.67 | `bonsai-2.5-27b-q2-0-v1` |

Full source hashes are in `scripts/bonsai25-files.json` and each release manifest. These are alternative weight layouts, not four components to load together. PTQ1_0 and PQ2_0 pack the same ternary weights differently; PQ2_0 is not inherently a higher-quality quantization. The MTP variant additionally contains a draft head and replaces the plain model file.

## Download from this repository

Open https://github.com/leo-kreisman/Ternary-Bonsai-2-27B-mlx-2bit/releases and select the required tag above. Download every `.partNNN` asset for that variant, plus `manifest.json`, `reconstruct.py` and `SHA256SUMS`, into a separate directory for each variant. Run:

```sh
python3 reconstruct.py
```

On Windows use `py reconstruct.py`. This checks each part, reconstructs the GGUF and verifies the original upstream whole-file SHA256. Parts are raw byte chunks, not independently loadable GGUF shards. Do not mix manifests or parts from different variants. Reconstruction needs free disk space for both chunks and the complete model. After successful verification, the chunks can be removed if desired.

Weights are GitHub Release assets, not Git blobs. `git pull` does not download them. No Hugging Face access is needed on the machine consuming these releases.

## Runtime selection

PTQ1_0, PQ2_0 and the integrated MTP path should use a current compatible PrismML llama.cpp build. The current source of truth is https://github.com/PrismML-Eng/Bonsai-demo and https://github.com/PrismML-Eng/llama.cpp . The older binary pinned by this repository's Bonsai 2 launcher must not be assumed to support Bonsai 2.5 MTP.

Q2_0 is supported by sufficiently recent upstream llama.cpp with the Bonsai Hadamard activation transform. Old builds can recognize the quantization name without correctly executing the model. Check upstream model instructions and run a correctness smoke test before accepting outputs. This supersedes older blanket statements in this repository that Q2_0 can never run upstream; those statements describe the earlier runtime state.

All four assets are GGUF for llama.cpp, including macOS GPU execution through its Metal backend. They are not MLX files and must not be passed to an MLX loader. Do not modify existing MLX config or runtime files to load them.

## Initial low-memory evaluation

Start with plain PTQ1_0, one request slot, text only, a modest populated context and no vision projector. Use the current compatible Prism binary explicitly; for example:

```sh
/path/to/current/prism/llama-server \
  -m /path/to/Ternary-Bonsai-2.5-27B-PTQ1_0.gguf \
  -ngl 99 -fa on -c 4096 --parallel 1 \
  --host 127.0.0.1 --port 8080
```

Verify sampling and reasoning settings against the included upstream model card. For MTP, use the `-mtp.gguf` file in place of the plain file and the current Prism runtime's documented `draft-mtp` configuration; check `--help` and startup logs. Do not add Nanbeige's DFlash2 drafter, which is model-specific and incompatible with this model.

An 8 GB inference allowance is not established by a 5.99 GB download. Runtime also needs context caches, recurrent state, compute buffers and application allocations. PTQ1_0 offers the most weight-memory headroom; PQ2_0 and Q2_0 leave substantially less. MTP adds both weights and verification buffers. Measure memory and swap rather than assuming any variant fits.

For each variant, record runtime revision, model hash, prompt length, output length, cache types, sampling, peak memory, prefill time, time to first token and decode tokens/s. Compare identical prompts with at least three runs. Check executable coding tasks and tool-call behavior, not only fluent output. Test longer contexts and MTP only after the baseline passes correctness and memory checks. No M3 throughput or 8 GB runtime fit is claimed by this mirror.

## Reproducible publication

The manually triggered `Mirror Bonsai 2.5 GGUF weights` workflow runs four independent jobs. Each downloads the pinned upstream file directly into 1 GiB chunks, verifies the complete upstream SHA256, rereads chunks to verify reconstruction, uploads assets, checks remote sizes, and publishes its release only after validation. It does not convert or re-quantize weights. License, notices and original model card accompany each release.
