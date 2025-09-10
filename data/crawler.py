import os
import re
import time
import hashlib
import requests
import markdownify
from tqdm import tqdm
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
from collections import deque

crawl_folder = 'markdown_data'
images_folder = os.path.join(crawl_folder, 'images')

os.makedirs(crawl_folder, exist_ok=True)
os.makedirs(images_folder, exist_ok=True)

VALID_FILE_EXTENSIONS = [
    '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
    '.txt', '.csv', '.html', '.htm'
]

VALID_IMAGE_EXTENSIONS = [
    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.bmp', '.ico'
]

EXCLUDE_SELECTORS = [
    "header", "footer", "#sub_nav_wrap", ".m_menu","#btn_more", "#sub_nav","#nav", "nav", ".navigation", ".menu", ".sidebar",
    ".breadcrumb", ".site-branding", ".site-footer", "#content-lower",
    ".region-sidebar-first", ".region-sidebar-second", ".ads", ".advertisement",
    ".social-share", ".comments", ".related-posts"
]

def get_base_domain(url):
    parsed = urlparse(url)
    return parsed.netloc

def is_vietnamese_url(url):
    """Kiểm tra xem URL có phải là trang tiếng Việt không"""
    parsed = urlparse(url)
    path = parsed.path.lower()
    
    # Chỉ chấp nhận URL có chứa /vn/vi hoặc bắt đầu bằng https://www.coca-cola.com/vn/vi
    if '/vn/vi' in path:
        return True
    
    # Nếu là trang chủ coca-cola.com mà không có locale, coi như OK
    if parsed.netloc == 'www.coca-cola.com' and (path == '/' or path == ''):
        return True
        
    return False

def url_to_filename(url, base_url, title=None):
    if title and title.strip() and title.strip() != "Không có tiêu đề":
        filename = title.strip()
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        filename = re.sub(r'\s+', '-', filename)
        if len(filename) > 100:
            filename = filename[:100]
        filename = filename.strip('-')
        return filename + ".md"
    if url.rstrip('/') == base_url.rstrip('/'):
        return "trang-chu.md"
    parsed = urlparse(url)
    path = parsed.path.strip('/').replace('/', '_')
    if not path:
        path = hashlib.md5(url.encode()).hexdigest()
    path = re.sub(r'[<>:"/\\|?*]', '_', path)
    return path + ".md"

def download_image(img_url, images_folder):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    try:
        response = requests.get(img_url, headers=headers, stream=True, timeout=10)
        if response.status_code == 200:
            parsed_url = urlparse(img_url)
            original_filename = os.path.basename(parsed_url.path)
            if not original_filename or '.' not in original_filename:
                file_hash = hashlib.md5(img_url.encode()).hexdigest()[:8]
                content_type = response.headers.get('content-type', '').lower()
                if 'jpeg' in content_type or 'jpg' in content_type:
                    ext = '.jpg'
                elif 'png' in content_type:
                    ext = '.png'
                elif 'gif' in content_type:
                    ext = '.gif'
                elif 'webp' in content_type:
                    ext = '.webp'
                elif 'svg' in content_type:
                    ext = '.svg'
                else:
                    ext = '.jpg'
                original_filename = f"image_{file_hash}{ext}"
            filename = re.sub(r'[<>:"/\\|?*]', '_', original_filename)
            filepath = os.path.join(images_folder, filename)
            counter = 1
            base_name, ext = os.path.splitext(filename)
            while os.path.exists(filepath):
                filename = f"{base_name}_{counter}{ext}"
                filepath = os.path.join(images_folder, filename)
                counter += 1
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            return os.path.join('images', filename)
        else:
            return None
    except Exception:
        return None

def download_file(url, files_folder):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    try:
        resp = requests.get(url, headers=headers, stream=True, timeout=30)
        if resp.status_code == 200:
            filename = os.path.basename(urlparse(url).path)
            if not filename:
                filename = hashlib.md5(url.encode()).hexdigest()
                ct = resp.headers.get('Content-Type', '').lower()
                if 'pdf' in ct: 
                    filename += '.pdf'
                elif 'word' in ct or 'document' in ct: 
                    filename += '.docx'
                elif 'excel' in ct or 'spreadsheet' in ct: 
                    filename += '.xlsx'
                elif 'powerpoint' in ct or 'presentation' in ct: 
                    filename += '.pptx'
                elif 'text/plain' in ct: 
                    filename += '.txt'
                elif 'text/html' in ct: 
                    filename += '.html'
                else: 
                    filename += '.bin'
            filepath = os.path.join(files_folder, filename)
            with open(filepath, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk: 
                        f.write(chunk)
            return True
        else:
            return False
    except Exception:
        return False

def should_download_file(url):
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in VALID_FILE_EXTENSIONS)

def is_image_url(url):
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in VALID_IMAGE_EXTENSIONS)

def clean_html_content(soup):
    for script in soup(["script", "style"]):
        script.decompose()
    from bs4 import Comment
    comments = soup.find_all(string=lambda text: isinstance(text, Comment))
    for comment in comments:
        comment.extract()
    extra_selectors = [
        "nav", ".nav", "#nav", ".navigation", ".main-nav", ".main-navigation",
        ".menu", ".main-menu", ".gnb", ".lnb", ".side-menu", ".sidebar", ".side-bar",
        ".footer", ".header", ".breadcrumb", ".sitemap", ".quick-menu", ".skip-nav",
        ".skip", ".accessibility", ".global-nav", "#sidebar", "#side-menu", "#sidebar-left", "#sidebar-right"
    ]
    for selector in EXCLUDE_SELECTORS + extra_selectors:
        for tag in soup.select(selector):
            tag.decompose()
    for ul in soup.find_all('ul'):
        links = ul.find_all('a', href=True)
        if links and all('menuno=' in a['href'] for a in links):
            ul.decompose()
    for a in soup.find_all('a', href=True):
        href = a['href']
        if href.startswith('?menuno=') or href.startswith('javascript:') or href.startswith('#'):
            a.decompose()
    for tag in soup.find_all():
        keep_attrs = ['href', 'src', 'alt', 'title']
        if tag.name in ['a', 'img', 'iframe']:
            tag.attrs = {k: v for k, v in tag.attrs.items() if k in keep_attrs}
        else:
            tag.attrs = {}
    return soup

def process_images_in_content(soup, base_url, images_folder):
    image_mapping = {}
    for img in soup.find_all('img', src=True):
        src = img['src'].strip()
        if not src:
            continue
        if not src.startswith(('http://', 'https://')):
            src = urljoin(base_url, src)
        local_path = download_image(src, images_folder)
        if local_path:
            image_mapping[src] = local_path
            img['src'] = local_path
    return soup, image_mapping

def extract_links_from_a_tags(soup, base_url):
    links = []
    for a in soup.find_all('a', href=True):
        href = a['href'].strip()
        if href and href != '#' and not href.startswith('javascript:'):
            full_url = urljoin(base_url, href)
            # Chỉ thêm vào danh sách nếu là URL tiếng Việt
            if is_vietnamese_url(full_url):
                links.append(full_url)
    return links

def normalize_url_for_comparison(url):
    try:
        parsed = urlparse(url)
        path = parsed.path.strip('/')
        query = parsed.query
        signature = f"{path}?{query}" if query else path
        return signature.lower()
    except:
        return url.lower()

def get_url_signature(url):
    return normalize_url_for_comparison(url)

def is_same_domain(url, base_domain):
    try:
        parsed = urlparse(url)
        return base_domain in parsed.netloc or parsed.netloc == base_domain
    except:
        return False

def discover_all_pages(base_url, max_depth=3):
    base_domain = get_base_domain(base_url)
    discovered = set()
    url_signatures = set()
    queue = deque([(base_url, 0)])
    temp_visited = set()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    print("Bắt đầu khám phá các trang tiếng Việt...")
    
    while queue:
        current_url, depth = queue.popleft()
        
        # Kiểm tra điều kiện dừng
        if (current_url.rstrip('/') in temp_visited or 
            depth > max_depth or 
            not is_same_domain(current_url, base_domain) or
            not is_vietnamese_url(current_url)):  # Thêm kiểm tra tiếng Việt
            continue
            
        signature = get_url_signature(current_url)
        if signature in url_signatures:
            continue
            
        try:
            print(f"  Đang khám phá (độ sâu {depth}): {current_url}")
            resp = requests.get(current_url, headers=headers, timeout=15)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.content, 'html.parser')
                links = extract_links_from_a_tags(soup, current_url)
                
                discovered.add(current_url)
                url_signatures.add(signature)
                temp_visited.add(current_url.rstrip('/'))
                
                # Thêm các link mới vào queue
                for link in links:
                    try:
                        if not link or not isinstance(link, str):
                            continue
                        link = link.split('#')[0].strip()
                        if not link:
                            continue
                        link_signature = get_url_signature(link)
                        if (is_same_domain(link, base_domain) and 
                            is_vietnamese_url(link) and  # Kiểm tra tiếng Việt
                            link.rstrip('/') not in temp_visited and
                            link_signature not in url_signatures and
                            depth < max_depth):
                            queue.append((link, depth + 1))
                    except Exception:
                        continue
        except Exception as e:
            print(f"    Lỗi khi truy cập {current_url}: {str(e)}")
            continue
        time.sleep(0.5)
    
    print(f"Hoàn thành khám phá. Tìm thấy {len(discovered)} trang tiếng Việt.")
    return list(discovered)

def crawl_and_save(url, folder, base_url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    # Kiểm tra URL có phải tiếng Việt không
    if not is_vietnamese_url(url):
        print(f"  Bỏ qua URL không phải tiếng Việt: {url}")
        return []
    
    if should_download_file(url):
        download_file(url, files_folder)
        return []
    try:
        resp = requests.get(url, headers=headers, timeout=30)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.content, 'html.parser')
            a_links = extract_links_from_a_tags(soup, url)
            content_selectors = [
                'div.field-item', 'div.field__item', 'div.main-content',
                'div.content-body', 'article .content', 'div.node-content',
                'div.body-content', 'div.entry-content', 'div.post-content',
                '.field-name-body', 'main', 'article'
            ]
            main_content = None
            for selector in content_selectors:
                elements = soup.select(selector)
                if elements:
                    main_content = elements[0]
                    break
            if not main_content:
                main_content = soup.find('div', {'id': 'content'}) or soup.find('body')
            if main_content:
                main_content = clean_html_content(main_content)
                main_content, image_mapping = process_images_in_content(
                    main_content, url, images_folder
                )
                iframe_info = []
                for idx, iframe in enumerate(main_content.find_all('iframe', src=True)):
                    src = iframe.get('src', '')
                    if src:
                        abs_src = urljoin(url, src)
                        iframe_info.append(f"Iframe {idx+1}: [{abs_src}]({abs_src})")
                markdown_content = markdownify.markdownify(
                    str(main_content),
                    heading_style="ATX",
                    wrap=0,
                    strip=['script', 'style', 'noscript', 'meta', 'link']
                )
                markdown_content = re.sub(r'\n\s*\n\s*\n', '\n\n', markdown_content)
                markdown_content = re.sub(r'[ \t]+', ' ', markdown_content)
                title = "Không có tiêu đề"
                if soup.title and soup.title.string:
                    title = soup.title.string.strip()
                elif soup.find('h1'):
                    title = soup.find('h1').get_text().strip()
                final_markdown = f"# {title}\n\n_Nguồn: [{url}]({url})_\n\n{markdown_content}"
                if iframe_info:
                    final_markdown += "\n\n## Embedded Content (iframes)\n\n" + "\n\n".join(iframe_info)
                if image_mapping:
                    final_markdown += f"\n\n## Images Downloaded\n\n"
                    for original_url, local_path in image_mapping.items():
                        final_markdown += f"- `{local_path}` (từ {original_url})\n"
                filename = url_to_filename(url, base_url, title)
                filepath = os.path.join(folder, filename)
                counter = 1
                original_filename = filename
                while os.path.exists(filepath):
                    base_name, ext = os.path.splitext(original_filename)
                    filename = f"{base_name}_{counter}{ext}"
                    filepath = os.path.join(folder, filename)
                    counter += 1
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(final_markdown)
                return a_links
            else:
                return []
        else:
            print(f"  Lỗi HTTP {resp.status_code} cho URL: {url}")
            return None
    except Exception as e:
        print(f"  Lỗi khi crawl {url}: {str(e)}")
        return None

def multi_level_crawl(base_url, max_depth=3, max_pages=50):
    base_domain = get_base_domain(base_url)
    
    print(f"Bắt đầu crawl website: {base_url}")
    print(f"Chỉ crawl các trang có URL chứa '/vn/vi'")
    print(f"Độ sâu tối đa: {max_depth}")
    print(f"Số trang tối đa: {max_pages}")
    print("-" * 50)
    
    all_pages = discover_all_pages(base_url, max_depth)
    if not all_pages:
        print("Không tìm thấy trang tiếng Việt nào để crawl!")
        return
    
    # Lọc chỉ các trang tiếng Việt
    vietnamese_pages = [url for url in all_pages if is_vietnamese_url(url)]
    
    pages_to_crawl = vietnamese_pages[:max_pages] if len(vietnamese_pages) > max_pages else vietnamese_pages
    print(f"Tổng số trang tiếng Việt tìm thấy: {len(vietnamese_pages)}")
    print(f"Sẽ crawl {len(pages_to_crawl)} trang")
    print("-" * 50)
    
    crawled_count = 0
    failed_count = 0
    for i, url in enumerate(pages_to_crawl, 1):
        print(f"[{i}/{len(pages_to_crawl)}] Crawling: {url}")
        try:
            links = crawl_and_save(url, crawl_folder, base_url)
            if links is not None:
                crawled_count += 1
                print(f"  ✓ Thành công - Tìm thấy {len(links)} liên kết tiếng Việt")
            else:
                failed_count += 1
                print(f"  ✗ Thất bại")
        except Exception as e:
            failed_count += 1
            print(f"  ✗ Lỗi: {str(e)}")
        time.sleep(1)
    
    print("-" * 50)
    print("KẾT QUẢ CRAWL:")
    print("Tổng số trang tiếng Việt khám phá:", len(vietnamese_pages))
    print("Số trang được chọn crawl:", len(pages_to_crawl))
    print("Crawl thành công:", crawled_count)
    print("Crawl thất bại:", failed_count)
    print("Dữ liệu được lưu trong:", crawl_folder)

if __name__ == "__main__":
    base_url = 'https://www.coca-cola.com/vn/vi/brands/coca-cola'
    multi_level_crawl(base_url, max_depth=2, max_pages=100)