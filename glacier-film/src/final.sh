# Resumable final render. Surface render (~11 GB RAM) and compositing (~4 GB) alternate in batches so they never share memory.
S=${S:-/tmp/claude-0/s/336761322096/scratchpad}; D=/home/user/Armstrong/glacier-film/src; cd $S; mkdir -p outf exf
LIMIT=${1:-6900}; rm -f exf/*_tmp.exr outf/*.tmp exf/*.done
comp(){ L=$(ls exf | grep -E '^f[0-9]+\.exr$' | sed 's/f0*\([0-9][0-9]*\)\.exr/\1/' | paste -sd,); [ -z "$L" ] || (cd $D; VOL=$S/w/libvol.so $S/venv/bin/python comp.py $S/hi $S/sim2 $S/exf $S/outf $L >> $S/w/fin_c.log 2>&1); rm -f exf/*.done; }
comp
while :; do
  T=$(for f in $(seq 0 347); do [ -f outf/$(printf f%04d.png $f) ] || echo $f; done | head -40 | paste -sd,)
  [ -z "$T" ] && break
  left=$((LIMIT-SECONDS-750)); [ $left -lt 400 ] && break
  TEX=w timeout $left venv/bin/python $D/shot.py hi sim2 exf 2560 1440 12 $T >> w/fin_r.log 2>&1; rm -f exf/*_tmp.exr
  comp
done
echo done $(ls outf/*.png | wc -l)
