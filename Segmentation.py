# Segmentation.py
import subprocess
import os


class Segmentation:

    @staticmethod
    def get_video_duration(video_path: str) -> float:
        """Retourne la durée totale d'une vidéo en secondes (ffprobe)."""

        if not os.path.isfile(video_path):
            raise FileNotFoundError(f"Vidéo introuvable : {video_path}")

        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path
        ]

        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        if result.returncode != 0 or not result.stdout.strip():
            raise RuntimeError(f"Erreur ffprobe : {result.stderr}")

        return float(result.stdout.strip())

    @staticmethod
    def segmenter(video: str, start: float, end: float, output: str):
        """Découpe un segment vidéo avec ffmpeg."""

        if not os.path.isfile(video):
            raise FileNotFoundError(f"Vidéo introuvable : {video}")

        start_time = float(start)
        end_time = float(end)

        if end_time <= start_time:
            raise ValueError("end doit être strictement supérieur à start")

        video_duration = Segmentation.get_video_duration(video)

        if start_time < 0 or end_time > video_duration:
            raise ValueError(
                f"Intervalle invalide : vidéo = {video_duration:.2f}s, "
                f"demandé = [{start_time}, {end_time}]"
            )

        duration = end_time - start_time

        os.makedirs(os.path.dirname(output), exist_ok=True)

        if os.path.exists(output):
            os.remove(output)

        print(f"Découpage : {start_time}s → {end_time}s (durée {duration:.2f}s)")

        try:
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss", str(start_time),
                    "-i", video,
                    "-to", str(end_time),
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "23",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    "-avoid_negative_ts", "make_zero",
                    output
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

            print(f"✅ Segment créé : {output}")

        except FileNotFoundError:
            raise RuntimeError("❌ ffmpeg introuvable (PATH incorrect)")
        except subprocess.CalledProcessError:
            raise RuntimeError("❌ Erreur lors de la découpe ffmpeg")
