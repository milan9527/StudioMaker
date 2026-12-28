# syntax=docker/dockerfile:1
# The modelling GPU (infra/lib/gpu-stack.ts). BASE is large and seldom changes: Blender and the 3D assets of Dockerfile.render plus PyTorch, diffusers, MediaPipe,
# numba and a C compiler. This file only adds the program (--link: without downloading BASE), so it builds in seconds on any machine (infra/deploy-gpu.sh; the context is backend/).
ARG BASE
FROM $BASE
COPY --link gpu_lab/server.py /srv/server.py
COPY --link worker.py /srv/app/
COPY --link studiomaker /srv/app/studiomaker
