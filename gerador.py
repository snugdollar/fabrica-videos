import os
import json
import asyncio
from google import genai
from google.genai import types
import edge_tts
from moviepy import ImageClip, AudioFileClip, TextClip, CompositeVideoClip, concatenate_videoclips

print("1. Conectando ao Gemini...")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = """
Create a 70-second vertical video script in English about personal finance education, smart saving habits, explaining basic financial terms, or simple ways to build wealth safely (no specific stock or crypto recommendations).
Target: ~175 words total so the narration lasts between 65 and 75 seconds.
Hook the viewer in the first 3 seconds. Use simple, engaging language.

Return ONLY valid JSON with this exact structure (no markdown, no extra text):
{
  "title": "Catchy video title with hashtags",
  "scenes": [
    {
      "narration": "First part of the spoken script (about 25-30 words).",
      "image_prompt": "Minimalist luxury aesthetic, clean modern office desk, golden hour lighting, photorealistic, vertical"
    }
  ]
}
Create 6 scenes total.
"""

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
)

raw_text = response.text.strip()
if raw_text.startswith("```json"):
    raw_text = raw_text[7:]
if raw_text.startswith("```"):
    raw_text = raw_text[3:]
if raw_text.endswith("```"):
    raw_text = raw_text[:-3]

data = json.loads(raw_text.strip())
print("Título gerado:", data["title"])

async def gerar_audio(texto, arquivo_saida):
    communicate = edge_tts.Communicate(texto, "en-US-AndrewNeural")
    await communicate.save(arquivo_saida)

clips = list()
font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

for i, scene in enumerate(data["scenes"]):
    print(f"Processando cena {i+1} de {len(data['scenes'])}...")
    audio_file = f"audio_{i}.mp3"
    img_file = f"img_{i}.jpg"
    
    # Gerar narração
    asyncio.run(gerar_audio(scene["narration"], audio_file))
    audio_clip = AudioFileClip(audio_file)
    duracao = audio_clip.duration
    
    # Gerar imagem vertical usando o Imagen 3 do próprio Google Gemini
    img_result = client.models.generate_images(
        model="imagen-3.0-generate-002",
        prompt=scene["image_prompt"],
        config=types.GenerateImagesConfig(
            number_of_images=1,
            aspect_ratio="9:16",
            output_mime_type="image/jpeg"
        )
    )
    for generated_image in img_result.generated_images:
        generated_image.image.save(img_file)
    
    # Criar clipe de imagem redimensionado para 1080x1920 com leve zoom
    img_clip = (
        ImageClip(img_file)
        .resized((1080, 1920))
        .with_duration(duracao)
        .resized(lambda t: 1 + 0.04 * (t / duracao))
        .with_position("center")
    )
    
    # Criar legenda centralizada
    txt_clip = (
        TextClip(
            font=font_path,
            text=scene["narration"],
            font_size=48,
            color="white",
            stroke_color="black",
            stroke_width=3,
            size=(900, None),
            method="caption",
            text_align="center"
        )
        .with_duration(duracao)
        .with_position(("center", 1220))
    )
    
    cena_final = CompositeVideoClip([img_clip, txt_clip], size=(1080, 1920)).with_audio(audio_clip)
    clips.append(cena_final)

print("Renderizando vídeo final...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_pronto.mp4", fps=24, codec="libx264", audio_codec="aac")

with open("titulo.txt", "w", encoding="utf-8") as f:
    f.write(data["title"])

print("Vídeo gerado com sucesso!")
