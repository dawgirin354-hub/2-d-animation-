import subprocess

cmd = [
    "ffmpeg", "-y",
    "-f", "lavfi", "-i", "color=c=#0B1220:s=1280x720:d=5",
    "-vf", "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='Cloud Render Machine Ready':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=(h-text_h)/2",
    "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "output.mp4"
]

subprocess.run(cmd, check=True)
print("Video created successfully: output.mp4")
