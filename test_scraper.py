import requests
from bs4 import BeautifulSoup
import os
import time
import re
import subprocess
import sys
from urllib.parse import urljoin
from datetime import datetime

class G1PoliticaScraperWithVideo:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.base_url = "https://g1.globo.com"
        self.output_dir = "scrappingoutput"
        self.create_main_directory()
        self.check_ytdlp()
        
    def check_ytdlp(self):
        try:
            result = subprocess.run(['yt-dlp', '--version'], capture_output=True, text=True)
            print(f"✅ yt-dlp encontrado: {result.stdout.strip()}")
            return True
        except FileNotFoundError:
            print("❌ yt-dlp não encontrado!")
            print("💡 Instale com: pip install yt-dlp")
            return False
        
    def create_main_directory(self):
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            print(f"📁 Diretório '{self.output_dir}' criado.")
    
    def sanitize_filename(self, filename):
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        filename = re.sub(r'[^\w\s-]', '', filename)
        filename = filename.replace(' ', '_')
        return filename[:80].strip()
    
    def get_article_links(self, url):
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            article_links = set()
            for link in soup.find_all('a', href=True):
                href = link.get('href')
                if href:
                    if href.startswith('/'):
                        href = urljoin(self.base_url, href)
                    if '/politica/' in href and '/noticia/' in href:
                        article_links.add(href)
            
            print(f"🔗 Encontrados {len(article_links)} links")
            return list(article_links)
        except Exception as e:
            print(f"❌ Erro ao obter links: {e}")
            return []
    
    def extract_text_content(self, soup):
        selectors = [
            'div.content-text__container p',
            'div.mc-article-body p',
            'article p',
            '.post-content p'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                texts = []
                for elem in elements:
                    text = elem.get_text(strip=True)
                    if len(text) > 20 and not any(skip in text.lower() for skip in ['menu', 'navegação', 'cookie']):
                        texts.append(text)
                if len(texts) > 1:
                    return "\n\n".join(texts)
        
        all_p = soup.find_all('p')
        texts = []
        for p in all_p:
            text = p.get_text(strip=True)
            if len(text) > 30 and not any(skip in text.lower() for skip in ['cookie', 'menu', 'publicidade', 'assinar']):
                texts.append(text)
        
        if texts:
            return "\n\n".join(texts[:15])
        
        return ""
    
    def extract_images(self, soup):
        images = []
        for img in soup.find_all('img'):
            src = img.get('src') or img.get('data-src') or img.get('data-original')
            if src:
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = urljoin(self.base_url, src)
                if (src.startswith('http') and len(src) > 30 and
                    any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']) and
                    not any(skip in src.lower() for skip in ['logo', 'icon', 'button'])):
                    caption = img.get('alt', '') or f"Imagem {len(images)+1}"
                    images.append({'url': src, 'caption': caption})
        return images[:15]

    # =====================
    #  NOVAS FUNÇÕES VÍDEOS
    # =====================
    def extract_video_urls(self, soup):
        """Extrai URLs de vídeos do Globoplay presentes na notícia"""
        video_urls = []

        # 1. Procurar atributos data-video-id
        for tag in soup.find_all(attrs={"data-video-id": True}):
            vid = tag.get("data-video-id")
            if vid and vid.isdigit():
                video_urls.append(f"https://globoplay.globo.com/v/{vid}/")

        # 2. Procurar dentro de scripts JSON (__NEXT_DATA__)
        for script in soup.find_all("script"):
            if script.string and "videoId" in script.string:
                ids = re.findall(r'"videoId":"(\d+)"', script.string)
                for vid in ids:
                    video_urls.append(f"https://globoplay.globo.com/v/{vid}/")

        return list(set(video_urls))

    def download_videos_with_ytdlp(self, soup, video_dir):
        video_urls = self.extract_video_urls(soup)
        if not video_urls:
            print("⚠️ Nenhum vídeo encontrado no HTML")
            return 0

        total_downloaded = 0
        for vurl in video_urls:
            print(f"🎥 Baixando: {vurl}")
            try:
                download_cmd = [
                    'yt-dlp',
                    '--no-warnings',
                    '--write-info-json',
                    '--write-thumbnail',
                    '-o', os.path.join(video_dir, '%(title)s.%(ext)s'),
                    vurl
                ]
                result = subprocess.run(download_cmd, capture_output=True, text=True, timeout=120)
                if result.returncode == 0:
                    total_downloaded += 1
                else:
                    print(f"⚠️ Erro no vídeo {vurl}: {result.stderr}")
            except Exception as e:
                print(f"❌ Falha no download do vídeo {vurl}: {e}")

        print(f"✅ Total de vídeos baixados: {total_downloaded}")
        return total_downloaded
    # =====================

    def extract_article_content(self, url):
        try:
            print(f"🔍 Processando: {url}")
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            title = "Titulo_nao_encontrado"
            for selector in ['h1.content-head__title', 'h1']:
                elem = soup.select_one(selector)
                if elem:
                    title = elem.get_text(strip=True)
                    break
            
            content = self.extract_text_content(soup)
            images = self.extract_images(soup)
            
            return {
                'title': title,
                'content': content,
                'images': images,
                'url': url,
                'soup': soup  # agora retornamos o soup também
            }
        except Exception as e:
            print(f"❌ Erro: {e}")
            return None
    
    def download_file(self, url, filepath):
        for attempt in range(3):
            try:
                response = self.session.get(url, timeout=30, stream=True)
                response.raise_for_status()
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                if os.path.getsize(filepath) > 500:
                    return True
                else:
                    os.remove(filepath)
            except Exception:
                time.sleep(1)
        return False
    
    def save_article(self, article_data):
        safe_title = self.sanitize_filename(article_data['title'])
        article_dir = os.path.join(self.output_dir, safe_title)
        os.makedirs(article_dir, exist_ok=True)
        
        video_dir = os.path.join(article_dir, 'videos')
        os.makedirs(video_dir, exist_ok=True)
        
        txt_path = os.path.join(article_dir, 'noticia.txt')
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f"TÍTULO: {article_data['title']}\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"URL: {article_data['url']}\n")
            f.write(f"EXTRAÍDO EM: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            f.write("CONTEÚDO:\n")
            f.write("-" * 40 + "\n\n")
            f.write(article_data['content'] if article_data['content'] else "Conteúdo não extraído")
        
        for i, img in enumerate(article_data['images']):
            img_url = img['url']
            ext = '.jpg'
            if '.png' in img_url:
                ext = '.png'
            elif '.webp' in img_url:
                ext = '.webp'
            img_path = os.path.join(article_dir, f'imagem_{i+1:02d}{ext}')
            self.download_file(img_url, img_path)
            time.sleep(0.3)
        
        # usar o soup que já veio
        videos_downloaded = self.download_videos_with_ytdlp(article_data['soup'], video_dir)
        
        print(f"🎥 Vídeos baixados: {videos_downloaded}")
        print(f"✅ Salvo em: {safe_title}")
        return True
    
    def run(self):
        if not self.check_ytdlp():
            input("Instale yt-dlp e tente novamente...")
            return
        
        while True:
            try:
                max_articles = int(input("Quantas notícias baixar? (1-10): "))
                if 1 <= max_articles <= 10:
                    break
                print("Digite um número entre 1 e 10")
            except ValueError:
                print("Digite um número válido")
        
        links = self.get_article_links("https://g1.globo.com/politica/")[:max_articles]
        success = 0
        for i, url in enumerate(links, 1):
            print(f"\n📰 ARTIGO {i}/{len(links)}")
            article = self.extract_article_content(url)
            if article and self.save_article(article):
                success += 1
            time.sleep(3)
        
        print(f"\n🎉 CONCLUÍDO: {success}/{len(links)} artigos")
        print(f"📁 Pasta: ./{self.output_dir}/")

if __name__ == "__main__":
    scraper = G1PoliticaScraperWithVideo()
    scraper.run()
