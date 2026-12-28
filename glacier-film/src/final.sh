# resumable: finished frames are skipped; exits cleanly before the 2 h task limit
S=/tmp/claude-0/s/336761322096/scratchpad; D=/home/user/Armstrong/glacier-film/src; cd $S; mkdir -p outf exf
one(){ (TEX=w timeout $2 venv/bin/python $D/shot.py hi sim2 exf 2560 1440 12 $1 >> w/fin_r.log 2>&1) & R=$!
 (cd $D; VOL=$S/w/libvol.so timeout $2 $S/venv/bin/python comp.py $S/hi $S/sim2 $S/exf $S/outf $1 >> $S/w/fin_c.log 2>&1); kill $R 2>/dev/null; wait $R 2>/dev/null; }
rm -f exf/*_tmp.exr outf/*.tmp

one 0:348 ${1:-6200}
ls outf/*.png | wc -l
