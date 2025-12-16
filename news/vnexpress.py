import requests
from bs4 import BeautifulSoup
import json
import os
import time
import re
from urllib.parse import urljoin
from datetime import datetime

class VnExpressCrawler:
    TOPIC_IDS = {
        'gia-vang': 1403,
        'gia-xang-dau': 3026,
    }
    
    # Thêm cấu hình cho subdomain khác
    SUBDOMAIN_CATEGORIES = {
        'showbiz': {
            'base_url': 'https://ngoisao.vnexpress.net',
            'path': '/showbiz/viet-nam'
        }
    }
    
    def __init__(self, category_path="du-lich", output_dir=None):
        # Kiểm tra xem có phải subdomain category không
        if category_path in self.SUBDOMAIN_CATEGORIES:
            config = self.SUBDOMAIN_CATEGORIES[category_path]
            self.base_url = config['base_url']
            self.category_path = config['path']
            self.category_url = self.base_url + self.category_path
            self.is_subdomain = True
            print(f"Subdomain category: {self.category_url}")
        else:
            self.base_url = "https://vnexpress.net"
            self.category_path = category_path
            self.is_subdomain = False
            
            # Xác định URL category dựa trên loại chủ đề
            if category_path in self.TOPIC_IDS:
                # Chủ đề đặc biệt: sử dụng /chu-de/
                topic_id = self.TOPIC_IDS[category_path]
                self.category_url = f"{self.base_url}/chu-de/{category_path}-{topic_id}"
                print(f"Chủ đề đặc biệt: {self.category_url}")
            else:
                # Category thông thường
                self.category_url = f"{self.base_url}/{category_path}"
                print(f"Category thông thường: {self.category_url}")
        
        # Tự động tạo tên thư mục output dựa trên category
        if output_dir is None:
            # Sử dụng tên category gốc (key) thay vì path
            category_name = category_path if not self.is_subdomain else list(self.SUBDOMAIN_CATEGORIES.keys())[
                list(self.SUBDOMAIN_CATEGORIES.values()).index(self.SUBDOMAIN_CATEGORIES[category_path])
            ] if category_path in self.SUBDOMAIN_CATEGORIES.values() else category_path
            
            # Đơn giản hóa: dùng category_path ban đầu
            output_dir = f"crawl_{category_path.replace('/', '_')}"
        
        self.output_dir = output_dir
        self.images_dir = os.path.join(output_dir, "images")
        self.json_file = os.path.join(output_dir, f"crawl_{category_path.replace('/', '_')}.json")
        
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        self.articles_data = []
        
        # Tạo thư mục
        os.makedirs(self.images_dir, exist_ok=True)
        
    def get_page(self, url, max_retries=3):
        """Lấy nội dung trang với retry"""
        for attempt in range(max_retries):
            try:
                response = requests.get(url, headers=self.headers, timeout=30)
                response.raise_for_status()
                return response
            except Exception as e:
                print(f"Lỗi lấy trang {url} (lần {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                else:
                    return None
    
    def extract_article_id(self, url):
        """Trích xuất ID bài viết từ URL"""
        match = re.search(r'-(\d+)\.html', url)
        return match.group(1) if match else None
    
    def get_article_links(self, max_pages=5):
        """Lấy danh sách link bài viết từ trang chủ mục và các trang phân trang"""
        article_links = []
        seen_urls = set()
        
        # Crawl nhiều trang
        for page in range(1, max_pages + 1):
            if page == 1:
                url = self.category_url
            else:
                # Xử lý URL phân trang
                if self.is_subdomain:
                    # Subdomain: thêm -pN vào cuối path
                    url = f"{self.category_url}-p{page}"
                elif self.category_path in self.TOPIC_IDS:
                    # Chủ đề đặc biệt: thêm -pN vào cuối
                    topic_id = self.TOPIC_IDS[self.category_path]
                    url = f"{self.base_url}/chu-de/{self.category_path}-{topic_id}-p{page}"
                else:
                    # Category thông thường
                    url = f"{self.category_url}-p{page}"
            
            print(f"\nĐang crawl trang {page}: {url}")
            response = self.get_page(url)
            
            if not response:
                print(f"  ✗ Không thể lấy trang {page}")
                continue
            
            soup = BeautifulSoup(response.content, 'html.parser')
            page_links = []
            
            # Tìm tất cả link trong trang
            all_links = soup.find_all('a', href=True)
            
            for link in all_links:
                href = link.get('href', '').strip()
                
                # Bỏ qua các link rỗng
                if not href:
                    continue
                
                # Xây dựng URL đầy đủ
                if href.startswith('http'):
                    full_url = href
                elif href.startswith('/'):
                    full_url = self.base_url + href
                else:
                    continue
                
                if not href.endswith('.html'):
                    continue
                
                # Kiểm tra có ID số ở cuối URL không
                id_match = re.search(r'-(\d{4,})\.html$', full_url)
                if not id_match:
                    continue
                
                # Thêm vào list nếu chưa tồn tại
                if full_url not in seen_urls:
                    seen_urls.add(full_url)
                    page_links.append(full_url)
            
            article_links.extend(page_links)
            print(f"  ✓ Tìm thấy {len(page_links)} bài viết mới (Tổng: {len(article_links)})")
            
            # Delay giữa các trang
            if page < max_pages:
                time.sleep(1)
        
        print(f"\n{'='*60}")
        print(f"Tổng cộng tìm thấy: {len(article_links)} bài viết")
        if article_links:
            print(f"Ví dụ URL đầu tiên: {article_links[0]}")
            print(f"Ví dụ URL cuối: {article_links[-1]}")
        print(f"{'='*60}\n")
        
        return article_links
    
    def extract_date(self, soup, url):
        """Trích xuất ngày đăng"""
        try:
            # Thử các selector khác nhau
            date_selectors = [
                'span.date',
                'span[class*="date"]',
                'time',
                'meta[property="article:published_time"]',
                'meta[name="pubdate"]'
            ]
            
            for selector in date_selectors:
                if selector.startswith('meta'):
                    element = soup.find('meta', attrs={'property': 'article:published_time'} if 'property' in selector else {'name': 'pubdate'})
                    if element and element.get('content'):
                        return element.get('content')
                else:
                    element = soup.select_one(selector)
                    if element:
                        return element.text.strip()
            
            # Nếu không tìm thấy, dùng thời gian hiện tại
            return datetime.now().strftime("%d/%m/%Y %H:%M")
        except Exception as e:
            print(f"Lỗi trích xuất ngày: {e}")
            return datetime.now().strftime("%d/%m/%Y %H:%M")
    
    def extract_title(self, soup):
        """Trích xuất tiêu đề"""
        try:
            # Thử các selector khác nhau
            title_selectors = [
                'h1.title-detail',
                'h1[class*="title"]',
                'h1',
                'meta[property="og:title"]'
            ]
            
            for selector in title_selectors:
                if selector.startswith('meta'):
                    element = soup.find('meta', property='og:title')
                    if element and element.get('content'):
                        return element.get('content')
                else:
                    element = soup.select_one(selector)
                    if element:
                        return element.text.strip()
            
            return "Không có tiêu đề"
        except Exception as e:
            print(f"Lỗi trích xuất tiêu đề: {e}")
            return "Không có tiêu đề"
    
    def extract_content(self, soup):
        """Trích xuất nội dung bài viết"""
        try:
            content_parts = []
            
            # Lấy description/lead (tóm tắt ở đầu bài)
            desc = soup.select_one('p.description, p[class*="description"], p.lead')
            if desc:
                desc_text = desc.text.strip()
                if desc_text:
                    content_parts.append(desc_text)
            
            # Tìm article.fck_detail - đây là container chính chứa nội dung
            article_body = soup.select_one('article.fck_detail')
            
            if not article_body:
                # Fallback: tìm các biến thể khác
                article_body = soup.select_one('div.fck_detail, article, div[class*="content-detail"]')
            
            if article_body:
                paragraphs = article_body.find_all('p')
                
                for p in paragraphs:
                    # Lấy class của thẻ p
                    classes = p.get('class', [])
                    class_str = ' '.join(classes) if classes else ''

                    skip_classes = ['author', 'date', 'source', 
                                  'fig-caption', 'Image', 'caption', 'ads', 'related']
                    
                    # Nếu có class cần bỏ qua thì skip
                    if any(skip_class in class_str for skip_class in skip_classes):
                        continue
                    
                    # Lấy text
                    text = p.get_text(strip=True)
                    
                    # Bỏ qua đoạn quá ngắn
                    if not text or len(text) < 10:
                        continue
                    
                    # Bỏ qua credit ảnh (dòng chỉ có "Ảnh: nguồn")
                    if text.startswith('Ảnh:') or (len(text) < 50 and 'Ảnh' in text):
                        continue
                    
                    # Bỏ qua nếu trùng với description
                    if desc and text == desc_text:
                        continue
                    
                    content_parts.append(text)
            
            # Loại bỏ trùng lặp liên tiếp
            final_content = []
            prev_text = None
            for text in content_parts:
                if text != prev_text:
                    final_content.append(text)
                    prev_text = text
            
            return '\n\n'.join(final_content)
        except Exception as e:
            print(f"Lỗi trích xuất nội dung: {e}")
            return ""
    
    def download_image(self, img_url, article_id, index):
        """Tải ảnh về máy"""
        try:
            # Tạo tên file
            filename = f"{article_id}_{index}.jpg"
            filepath = os.path.join(self.images_dir, filename)
            
            # Kiểm tra đã tồn tại
            if os.path.exists(filepath):
                return filename
            
            # Tải ảnh
            response = self.get_page(img_url)
            if response and response.status_code == 200:
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                print(f"  ✓ Đã tải: {filename}")
                return filename
            return None
        except Exception as e:
            print(f"  ✗ Lỗi tải ảnh {img_url}: {e}")
            return None
    
    def extract_images(self, soup, article_id):
        """Trích xuất và tải tất cả ảnh"""
        try:
            images = []
            img_elements = soup.select('article img, div.fck_detail img, figure img')
            
            for idx, img in enumerate(img_elements, 1):
                img_url = img.get('data-src') or img.get('src')
                
                if img_url:
                    # Xử lý URL
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    elif img_url.startswith('/'):
                        img_url = urljoin(self.base_url, img_url)
                    
                    # Bỏ qua các ảnh nhỏ (icon, logo...)
                    if any(x in img_url.lower() for x in ['logo', 'icon', 'avatar', 'graphics']):
                        continue
                    
                    # Tải ảnh
                    filename = self.download_image(img_url, article_id, idx)
                    if filename:
                        images.append({
                            'url': img_url,
                            'filename': filename,
                            'alt': img.get('alt', '')
                        })
            
            return images
        except Exception as e:
            print(f"Lỗi trích xuất ảnh: {e}")
            return []
    
    def extract_videos(self, soup):
        """Trích xuất video links"""
        try:
            videos = []
            
            # Tìm iframe video
            iframes = soup.find_all('iframe')
            for iframe in iframes:
                src = iframe.get('src', '')
                if any(domain in src for domain in ['youtube.com', 'vimeo.com', 'video.vnexpress.net']):
                    videos.append({
                        'type': 'iframe',
                        'url': src
                    })
            
            # Tìm video tags
            video_tags = soup.find_all('video')
            for video in video_tags:
                src = video.get('src') or (video.find('source') and video.find('source').get('src'))
                if src:
                    videos.append({
                        'type': 'video',
                        'url': src
                    })
            
            return videos
        except Exception as e:
            print(f"Lỗi trích xuất video: {e}")
            return []
    
    def crawl_article(self, url):
        """Crawl chi tiết một bài viết"""
        try:
            article_id = self.extract_article_id(url)
            if not article_id:
                print(f"Không thể trích xuất ID từ URL: {url}")
                return None
            
            print(f"\n[{article_id}] Đang crawl: {url}")
            
            response = self.get_page(url)
            if not response:
                return None
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Trích xuất thông tin
            print(f"  → Trích xuất dữ liệu...")
            article_data = {
                'id': article_id,
                'url': url,
                'date': self.extract_date(soup, url),
                'title': self.extract_title(soup),
                'content': self.extract_content(soup),
                'images': self.extract_images(soup, article_id),
                'videos': self.extract_videos(soup)
            }
            
            print(f"  → Tiêu đề: {article_data['title'][:50]}...")
            print(f"  → Nội dung: {len(article_data['content'])} ký tự")
            print(f"  → Ảnh: {len(article_data['images'])} ảnh")
            print(f"  → Video: {len(article_data['videos'])} video")
            
            return article_data
            
        except Exception as e:
            print(f"Lỗi crawl bài viết {url}: {e}")
            return None
    
    def save_json(self):
        """Lưu dữ liệu ra file JSON"""
        try:
            with open(self.json_file, 'w', encoding='utf-8') as f:
                json.dump(self.articles_data, f, ensure_ascii=False, indent=2)
            print(f"\n✓ Đã lưu {len(self.articles_data)} bài viết vào: {self.json_file}")
        except Exception as e:
            print(f"Lỗi lưu JSON: {e}")
    
    def run(self, max_articles=None, max_pages=5):
        """Chạy crawler"""
        print("=" * 80)
        print(f"VNEXPRESS CRAWLER - Chuyên mục: {self.category_path.upper()}")
        print("=" * 80)
        
        # Lấy danh sách bài viết từ nhiều trang
        article_links = self.get_article_links(max_pages=max_pages)
        
        if not article_links:
            print("Không tìm thấy bài viết nào!")
            return
        
        # Giới hạn số bài nếu cần
        if max_articles:
            article_links = article_links[:max_articles]
        
        print(f"\nBắt đầu crawl {len(article_links)} bài viết...\n")
        
        # Crawl từng bài
        for idx, url in enumerate(article_links, 1):
            print(f"\n[{idx}/{len(article_links)}] ", end="")
            
            article_data = self.crawl_article(url)
            
            if article_data:
                self.articles_data.append(article_data)
                if idx % 5 == 0:
                    self.save_json()

            time.sleep(1)
        
        # Lưu lần cuối
        self.save_json()
        
        print("\n" + "=" * 80)
        print("HOÀN THÀNH!")
        print("=" * 80)
        print(f"Chuyên mục: {self.category_path}")
        print(f"Tổng số bài viết: {len(self.articles_data)}")
        print(f"File JSON: {self.json_file}")
        print(f"Thư mục ảnh: {self.images_dir}")
        print("=" * 80)



if __name__ == "__main__":
    
    # Thay đổi CATEGORY ở đây để crawl các chuyên mục khác nhau:
    # - "du-lich": Du lịch (category thông thường)
    # - "gia-vang": Giá vàng (chủ đề đặc biệt)
    # - "gia-xang-dau": Giá xăng dầu (chủ đề đặc biệt)
    # - "showbiz": Showbiz Việt Nam (subdomain ngoisao.vnexpress.net)
    
    CATEGORY = "showbiz"
    
    crawler = VnExpressCrawler(category_path=CATEGORY)
    crawler.run(max_articles=20, max_pages=3)