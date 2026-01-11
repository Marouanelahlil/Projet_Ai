import ffmpeg
import os

class Conversion:

    @staticmethod
    def MP4_to_MP3(video_path: str, output_path: str = None):
        try:
            
            if output_path is None:
                base, _ = os.path.splitext(video_path)
                output_path = base + ".mp3"

            (
                ffmpeg
                .input(video_path)
                .output(
                    output_path,
                    acodec='libmp3lame',
                    audio_bitrate='192k',
                    vn=None,
                    loglevel="error"
                )
                .overwrite_output()
                .run()
            )

            print(f"✅ Conversion terminée : {output_path}")
            
            return output_path 

        except Exception as e:
            print(f"❌ Erreur lors de la conversion : {e}")
