# Jupyter Integration Boundary (not active in v1.0)

Independent MIT does not launch or manage Jupyter servers in version 1.0. Code execution is handled by the **Laboratory** application (Python, C, C++, RISC-V simulation) and notebooks (`.ipynb`) are accepted as uploaded assignment files.

## What exists today

- **Laboratory app:** `POST /api/lab/run/` runs Python/C/C++ code in a sandbox (Docker when available, otherwise a restricted local subprocess with rlimits and timeouts). Exercises run automated tests and store attempts (`LabSubmission`).
- **Notebook uploads:** `.ipynb` is in `ALLOWED_UPLOAD_EXTENSIONS`; a student can submit a notebook file for an assignment and staff can grade it manually or with AI assistance on the extracted text.
- **Visual appendix:** the Laboratory page provides a plain editor with stdin/stdout output, no kernel state between runs.

## Why Jupyter server management is out of scope for v1.0

- A Jupyter server per student is a multi-process, multi-port service with its own authentication and security surface.
- The platform is local-first and must work without Python notebook servers or extra system services.
- Sandboxed execution already gives reproducible grading without notebook state drift.

## Intended boundary for a future integration

If a Jupyter integration is added later, it should:

1. Treat a Jupyter server (JupyterHub or single-user) as an **external tool**; Independent MIT does not embed a kernel.
2. Store notebook execution outputs as attachments on `Submission` or `LabSubmission` with `source="jupyter"` and a clear note that outputs come from the student's own environment (not verified by the platform).
3. Never execute student notebooks on the host without the sandbox.
4. Use the same AI rules: notebook content is untrusted text.
5. Reserve settings under a new `JUPYTER_*` group; none exist yet.

## Files

This folder contains only this note. No executable Jupyter client code is included in v1.0.
