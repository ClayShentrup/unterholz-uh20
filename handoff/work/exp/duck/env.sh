# source this first: UH20_WORK must be set to this pack's work/ folder, P to the Python of the main environment, PHON_PY to the one with MoSQITo
: "${UH20_WORK:?set UH20_WORK to the work/ folder}"; : "${P:?set P to the Python with numpy, scipy, soundfile, pyloudnorm}"
export UH20_WORK P PY="$P" PHON_PY OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1; cd "$UH20_WORK/exp/duck"
