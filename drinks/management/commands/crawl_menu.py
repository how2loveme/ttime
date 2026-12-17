import json
import os
import re
import time
import requests
from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand
from drinks.models import Category, MenuItem, CoffeeShop

BASE_URL = "https://composecoffee.com"
LIST_PATH = "/index.php"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
}
# 음료가 아닌 카테고리 (크롤링/표시 제외)
EXCLUDED_CATEGORIES = {'푸드ㆍ디저트'}
# 음료/푸드가 혼합된 카테고리 — 메뉴 단위 필터링 적용
RECOMMENDED_CATEGORY = '추천메뉴'
# 추천메뉴 내 비음료 키워드 (매칭 시 음료 아님으로 처리)
NON_DRINK_KEYWORDS = re.compile(
    r'바게트|크루아상|프레쉬롤|치아바타|소프트|와플|티라미수|마카롱|쿠키|크룽지|'
    r'붕어빵|치즈케익|젤라또|요거빙|팥빙|생크림롤|딸기생크림롤|빵'
)


class Command(BaseCommand):
    help = '컴포즈커피 dispCafemenuGalleryList 기반 메뉴 크롤링'

    def add_arguments(self, parser):
        parser.add_argument('--fallback', action='store_true')
        parser.add_argument('--coffee-shop', type=str, help='커피점 ID 또는 이름')

    def handle(self, *args, **options):
        try:
            # 커피점 파라미터 처리
            coffee_shop = options.get('coffee_shop')
            if coffee_shop:
                try:
                    # ID로 찾기 시도
                    self.coffee_shop = CoffeeShop.objects.get(id=coffee_shop)
                except (CoffeeShop.DoesNotExist, ValueError):
                    # 이름으로 찾기 시도
                    self.coffee_shop = CoffeeShop.objects.get(name__icontains=coffee_shop)
            else:
                # 기본 커피점 (컴포즈커피 신도림점)
                self.coffee_shop, _ = CoffeeShop.objects.get_or_create(
                    name='컴포즈커피',
                    branch_name='신도림점',
                    defaults={
                        'website_url': 'https://composecoffee.com',
                        'description': '기본 컴포즈커피 신도림점',
                        'is_active': True
                    }
                )

            self.stdout.write(f"크롤링 대상 커피점: {self.coffee_shop}")
            self.crawl()
        except Exception as e:
            self.stderr.write(f"크롤링 실패: {e}")
            if options.get('fallback'):
                self.stdout.write("fallback 모드: 기존 DB 데이터 유지")
                return
            raise

    def get_soup(self, params):
        resp = requests.get(f"{BASE_URL}{LIST_PATH}", params=params,
                            headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, 'html.parser')

    def get_categories(self):
        soup = self.get_soup({'mid': 'compose', 'act': 'dispCafemenuGalleryList'})
        filter_div = soup.select_one('.cafemenu-category-filter')
        categories = []
        for a_tag in filter_div.select('a.cafemenu-category-btn'):
            cat_srl = a_tag.get('data-category')
            name = a_tag.get_text(strip=True)
            if cat_srl and cat_srl != 'all' and name:
                categories.append({'srl': cat_srl, 'name': name})
        return categories

    def get_last_page(self, soup):
        pagination = soup.select_one('.pagination')
        if not pagination:
            return 1
        page_numbers = []
        for a_tag in pagination.select('a'):
            href = a_tag.get('href', '')
            match = re.search(r'page=(\d+)', href)
            if match:
                page_numbers.append(int(match.group(1)))
        return max(page_numbers) if page_numbers else 1

    def classify_drinks_ai(self, names):
        """OpenAI 호환 API로 메뉴명이 음료인지 분류. {name: bool} 반환.

        환경변수:
          MENU_AI_API_KEY  (없으면 AI 분류 스킵)
          MENU_AI_BASE_URL (기본 https://api.openai.com/v1)
          MENU_AI_MODEL    (기본 gpt-4o-mini)
        """
        api_key = os.environ.get('MENU_AI_API_KEY')
        if not api_key or not names:
            return {}
        base_url = os.environ.get('MENU_AI_BASE_URL', 'https://api.openai.com/v1')
        model = os.environ.get('MENU_AI_MODEL', 'gpt-4o-mini')
        prompt = (
            "다음은 커피숍 메뉴 이름 목록이다. 각 항목이 '마시는 음료'인지 여부만 "
            "판단해 JSON으로 답하라. 디저트, 베이커리, 굿즈 등 마시지 않는 것은 false.\n"
            "응답 형식: {\"results\": {\"메뉴명\": true|false, ...}}\n\n"
            + "\n".join(f"- {name}" for name in names)
        )
        try:
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                },
                timeout=60,
            )
            resp.raise_for_status()
            content = resp.json()['choices'][0]['message']['content']
            results = json.loads(content).get('results', {})
            return {name: bool(results.get(name)) for name in names if name in results}
        except Exception as e:
            self.stderr.write(f"AI 분류 실패 (메뉴는 유지 처리): {e}")
            return {}

    def save_menu_item(self, coffee_shop, category_obj, name, image_url, is_drink=None):
        defaults = {
            'category': category_obj,
            'image_url': image_url,
            'is_available': True,
        }
        if is_drink is not None:
            defaults['is_drink'] = is_drink
        MenuItem.objects.update_or_create(
            coffee_shop=coffee_shop,
            name=name,
            defaults=defaults,
        )

    def crawl(self):
        categories = self.get_categories()
        self.stdout.write(f"카테고리 {len(categories)}개 발견: {[c['name'] for c in categories]}")

        seen_names = set()

        for cat in categories:
            if cat['name'] in EXCLUDED_CATEGORIES:
                self.stdout.write(f"[{cat['name']}] 제외 카테고리 — 크롤링 스킵")
                continue

            is_recommended = cat['name'] == RECOMMENDED_CATEGORY
            category_obj, _ = Category.objects.get_or_create(
                coffee_shop=self.coffee_shop,
                name=cat['name']
            )
            page = 1
            last_page = 1
            deferred = []  # 추천메뉴: AI 분류 대기 (name, image_url)

            while page <= last_page:
                params = {
                    'mid': 'compose',
                    'act': 'dispCafemenuGalleryList',
                    'category_srl': cat['srl'],
                    'page': page,
                }
                soup = self.get_soup(params)

                if page == 1:
                    last_page = self.get_last_page(soup)

                items = soup.select('.cafemenu-menu-grid > a.cafemenu-menu-item')
                for item in items:
                    name_tag = item.select_one('.cafemenu-menu-name')
                    img_tag = item.select_one('.cafemenu-menu-image img')
                    if not name_tag:
                        continue

                    item_name = name_tag.get_text(strip=True)
                    img_src = img_tag.get('src', '') if img_tag else ''
                    img_url = img_src if img_src.startswith('http') else f"{BASE_URL}{img_src}"

                    if is_recommended:
                        if NON_DRINK_KEYWORDS.search(item_name):
                            # 키워드 매칭 비음료: 캐시(is_drink=False)만 남기고 등록 안 함
                            MenuItem.objects.filter(
                                coffee_shop=self.coffee_shop, name=item_name
                            ).update(is_drink=False)
                            continue
                        existing = MenuItem.objects.filter(
                            coffee_shop=self.coffee_shop, name=item_name
                        ).first()
                        if existing and existing.is_drink is False:
                            continue
                        if existing and existing.is_drink is True:
                            seen_names.add(item_name)
                            self.save_menu_item(self.coffee_shop, category_obj,
                                                item_name, img_url, is_drink=True)
                            continue
                        deferred.append((item_name, img_url))
                        continue

                    seen_names.add(item_name)
                    self.save_menu_item(self.coffee_shop, category_obj, item_name, img_url)

                self.stdout.write(f"[{cat['name']}] {page}/{last_page} 페이지 완료 ({len(items)}개)")
                page += 1
                time.sleep(0.3)  # 서버 부담 줄이기 위한 딜레이

            if deferred:
                verdicts = self.classify_drinks_ai([name for name, _ in deferred])
                kept = 0
                for item_name, img_url in deferred:
                    is_drink = verdicts.get(item_name)
                    if is_drink is False:
                        MenuItem.objects.filter(
                            coffee_shop=self.coffee_shop, name=item_name
                        ).update(is_drink=False)
                        continue
                    seen_names.add(item_name)
                    kept += 1
                    self.save_menu_item(self.coffee_shop, category_obj,
                                        item_name, img_url, is_drink=is_drink)
                self.stdout.write(
                    f"[{cat['name']}] AI 분류: {len(deferred)}개 중 {kept}개 유지"
                    + ("" if verdicts else " (AI 미사용 — 전부 유지)")
                )

        unavailable_count = MenuItem.objects.filter(
            coffee_shop=self.coffee_shop
        ).exclude(name__in=seen_names).update(is_available=False)
        self.stdout.write(
            f"크롤링 완료: 총 {len(seen_names)}개 메뉴 확인, "
            f"{unavailable_count}개 메뉴는 미사용 처리됨"
        )