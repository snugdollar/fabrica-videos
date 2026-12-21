import os
import json
import asyncio
import urllib.request
import urllib.parse
from google import genai
import edge_tts
from moviepy import ImageClip, AudioFileClip, TextClip, CompositeVideoClip, concatenate_videoclips

# 1. Configurar Gemini e gerar roteiro + cenas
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
      "image_prompt": "Minimalist luxury aesthetic, clean modern office desk, golden hour lighting, photorealistic, vertical 9:16"
    }
  ]
}
Create 6 scenes total.
"""

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,
)

raw_text = response.text.strip()
if raw_text.startswith("```json"):
    raw_text = raw_text[7:]
if raw_text.endswith("```"):
    raw_text = raw_text[:-3]

data = json.loads(raw_text.strip())
print("Título gerado:", data["title"])

# 2. Gerar áudio e imagens para cada cena
async def gerar_audio(texto, arquivo_saida):
    communicate = edge_tts.Communicate(texto, "en-US-AndrewNeural")
    await communicate.save(arquivo_saida)

clips = []

for i, scene in enumerate(data["scenes"]):
    audio_file = f"audio_{i}.mp3"
    img_file = f"img_{i}.jpg"
    
    # Gerar narração
    asyncio.run(gerar_audio(scene["narration"], audio_file))
    audio_clip = AudioFileClip(audio_file)
    duracao = audio_clip.duration
    
    # Baixar imagem gerada por IA gratuita (Pollinations)
    prompt_encoded = urllib.parse.quote(scene["image_prompt"])
    url = f"https://pollinations.ai{prompt_encoded}?width=1080&height=1920&nologo=true&seed={i+10}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as resp, open(img_file, 'wb') as f:
        f.write(resp.read())
    
    # Criar clipe de imagem com leve zoom (movimento)
    img_clip = (
        ImageClip(img_file)
        .with_duration(duracao)
        .resized(lambda t: 1 + 0.04 * (t / duracao))
        .with_position("center")
    )
    
    # Criar legenda centralizada
    txt_clip = (
        TextClip(
            text=scene["narration"],
            font_size=52,
            color="white",
            stroke_color="black",
            stroke_width=3,
            size=(920, None),
            method="caption",
            text_align="center"
        )
        .with_duration(duracao)
        .with_position(("center", 1250))
    )
    
    cena_final = CompositeVideoClip([img_clip, txt_clip], size=(1080, 1920)).with_audio(audio_clip)
    clips.append(cena_final)

# 3. Juntar tudo e salvar vídeo final
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_pronto.mp4", fps=24, codec="libx264", audio_codec="aac")

with open("titulo.txt", "w", encoding="utf-8") as f:
    f.write(data["title"])

print("Vídeo gerado com sucesso!")
