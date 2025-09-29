import requests
from bs4 import BeautifulSoup
import os
import time
import re
import subprocess
from urllib.parse import urljoin
from datetime import datetime

class CNNBrasilPoliticaScraperWithVideo:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.base_url = "https://www.cnnbrasil.com.br"
        # Pasta final = scrappingoutput/CNNOUTPUT
        self.output_dir = os.path.join("scrappingoutput", "CNNOUTPUT")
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
                        href_full = urljoin(self.base_url, href)
                    else:
                        href_full = href
                    if '/politica/' in href_full and href_full.startswith(self.base_url):
                        article_links.add(href_full)
            
            print(f"🔗 Encontrados {len(article_links)} links")
            return list(article_links)
        except Exception as e:
            print(f"❌ Erro ao obter links: {e}")
            return []
    
    def extract_text_content(self, soup):
        texts = []
        selectors = [
            'div.sc-article-body p',
            'div.article__content p',
            'article p',
            '.post-content p',
        ]
        for selector in selectors:
            for elem in soup.select(selector):
                text = elem.get_text(strip=True)
                if len(text) > 20 and not any(skip in text.lower() for skip in ['menu', 'cookie', 'publicidade', 'anuncie']):
                    texts.append(text)
        if texts:
            return "\n\n".join(texts)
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
                    not any(skip in src.lower() for skip in ['logo', 'icon', 'thumb'])):
                    images.append({'url': src, 'caption': img.get('alt', '') or "Imagem"})
        return images[:15]
    
    def extract_video_urls(self, soup):
        video_urls = []
        for video_tag in soup.find_all('video'):
            src = video_tag.get('src')
            if src:
                if src.startswith('/'):
                    src = urljoin(self.base_url, src)
                video_urls.append(src)
            for source in video_tag.find_all('source'):
                s = source.get('src')
                if s:
                    if s.startswith('/'):
                        s = urljoin(self.base_url, s)
                    video_urls.append(s)
        for script in soup.find_all('script'):
            if script.string:
                found = re.findall(r'(https?://[^\s"\']+\.(mp4|m3u8|webm))', script.string)
                for (url_vid, ext) in found:
                    video_urls.append(url_vid)
        return list(set(video_urls))
    
    def download_videos_with_ytdlp(self, soup, article_dir, article_url=None):
        total_downloaded = 0
        video_urls = self.extract_video_urls(soup)
        
        if video_urls:
            for vurl in video_urls:
                print(f"🎥 Baixando vídeo direto: {vurl}")
                try:
                    cmd = [
                        'yt-dlp',
                        '--no-warnings',
                        '-o', os.path.join(article_dir, '%(title)s.%(ext)s'),
                        vurl
                    ]
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                    if result.returncode == 0:
                        total_downloaded += 1
                    else:
                        print(f"⚠️ Erro ao baixar {vurl}: {result.stderr}")
                except Exception as e:
                    print(f"❌ Falha ao baixar {vurl}: {e}")
        else:
            if article_url:
                print(f"⚠️ Nenhum vídeo direto encontrado, tentando fallback yt-dlp: {article_url}")
                try:
                    cmd2 = [
                        'yt-dlp',
                        '--no-warnings',
                        '-o', os.path.join(article_dir, '%(title)s.%(ext)s'),
                        article_url
                    ]
                    result2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=180)
                    if result2.returncode == 0:
                        total_downloaded += 1
                    else:
                        print(f"⚠️ Erro no fallback: {result2.stderr}")
                except Exception as e:
                    print(f"❌ Fallback falhou: {e}")
        
        print(f"✅ Total de vídeos baixados: {total_downloaded}")
        return total_downloaded

    def extract_article_content(self, url):
        try:
            print(f"🔍 Processando: {url}")
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            title = "Titulo_nao_encontrado"
            elem = soup.find('h1')
            if elem:
                title = elem.get_text(strip=True)
            
            content = self.extract_text_content(soup)
            images = self.extract_images(soup)
            
            return {
                'title': title,
                'content': content,
                'images': images,
                'url': url,
                'soup': soup
            }
        except Exception as e:
            print(f"❌ Erro extraindo artigo: {e}")
            return None

    def download_file(self, url, filepath):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=30, stream=True)
                resp.raise_for_status()
                with open(filepath, 'wb') as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                if os.path.getsize(filepath) > 500:
                    return True
                else:
                    os.remove(filepath)
            except Exception as e:
                print(f"   ❌ Tentativa {attempt+1} falhou: {e}")
                time.sleep(1)
        return False

    def save_article(self, article_data):
        safe_title = self.sanitize_filename(article_data['title'])
        article_dir = os.path.join(self.output_dir, safe_title)
        os.makedirs(article_dir, exist_ok=True)
        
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
            ext = '.jpg'
            img_url = img['url']
            if '.png' in img_url:
                ext = '.png'
            elif '.webp' in img_url:
                ext = '.webp'
            img_path = os.path.join(article_dir, f'imagem_{i+1:02d}{ext}')
            self.download_file(img_url, img_path)
            time.sleep(0.3)
        
        vids = self.download_videos_with_ytdlp(article_data['soup'], article_dir, article_data['url'])
        print(f"🎥 Vídeos baixados: {vids}")
        print(f"✅ Salvo em: {safe_title}")
        return True

    def run(self):
        if not self.check_ytdlp():
            input("Instale yt-dlp e tente novamente...")
            return
        
        while True:
            try:
                max_articles = int(input("Quantas notícias da CNN Brasil política baixar? (1-10): "))
                if 1 <= max_articles <= 10:
                    break
                print("Digite um número entre 1 e 10")
            except ValueError:
                print("Digite um número válido")
        
        links = self.get_article_links("https://www.cnnbrasil.com.br/politica/")[:max_articles]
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
    scraper = CNNBrasilPoliticaScraperWithVideo()
    scraper.run()
