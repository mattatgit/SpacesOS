set -eo pipefail
mkdir -p out
node render.cjs | ffmpeg -hide_banner -loglevel error -f rawvideo -pixel_format rgba -video_size 1620x1080 -framerate 30 -i pipe:0 -vf scale=1620:1080:out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p -colorspace bt709 -color_trc bt709 -color_primaries bt709 -c:v libx264 -threads 4 -crf 16 -preset fast -tune animation -maxrate 15000k -bufsize 23000k -movflags +faststart -an -metadata title="Range II · Atmosphere 04 / 2971 · 8×" -y out/Moyo-Range-II-Atmosphere-04-8x.mp4
