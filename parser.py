import urllib
import requests
from bs4 import BeautifulSoup
import pandas as pd


def get_total_pages(html):
    """Получает общее количество страниц"""

    soup = BeautifulSoup(html, 'html.parser')

    pagination_div = soup.find('div', class_='module-pagination')
    if not pagination_div:
        return 1

    page_links = pagination_div.find_all('a', class_='dark_link')

    if not page_links:
        return 1

    # Извлекаем номера страниц из ссылок
    page_numbers = []
    for link in page_links:
        href = link.get('href', '')
        if 'PAGEN_2=' in href:
            try:
                page_num = int(href.split('PAGEN_2=')[1].split('&')[0])
                page_numbers.append(page_num)
            except ValueError:
                continue

    if page_numbers:
        return max(page_numbers)

    return 1


def get_product_links_from_page(html, base_url="https://magbo.ru"):
    """Извлекает все ссылки на товары со страницы"""

    soup = BeautifulSoup(html, 'html.parser')
    product_links = []
    item_titles = soup.find_all('div', class_='item-title')

    for title in item_titles:
        link = title.find('a', class_='dark_link')
        if link and link.get('href'):
            full_url = urllib.parse.urljoin(base_url, link.get('href'))
            product_links.append(full_url)

    return product_links


def scrape_all_product_links(request, base_url='https://magbo.ru'):
    """Собирает ссылки на все товары со всех страниц поиска"""

    search_url = f'{base_url}/catalog/?q={request}&s=Найти'

    headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    all_product_links = []

    response = requests.get(search_url, headers=headers)
    if response.status_code != 200:
        print(f"Ошибка при запросе: {response.status_code}")
        return []

    html = response.text
    total_pages = get_total_pages(html)
    print(f"Найдено страниц: {total_pages}")
    links_page_1 = get_product_links_from_page(html)
    all_product_links.extend(links_page_1)
    print(f"Страница 1: найдено {len(links_page_1)} товаров")

    for page in range(2, total_pages + 1):
        if '?' in search_url:
            page_url = f"{search_url}&PAGEN_2={page}"
        else:
            page_url = f"{search_url}?PAGEN_2={page}"

        print(f"Обрабатывается страница {page}: {page_url}")

        response = requests.get(page_url, headers=headers)
        if response.status_code == 200:
            page_links = get_product_links_from_page(response.text)
            all_product_links.extend(page_links)
            print(f"Страница {page}: найдено {len(page_links)} товаров")
        else:
            print(f"Ошибка при запросе страницы {page}: {response.status_code}")

    print(f"Всего собрано ссылок: {len(all_product_links)}")
    return all_product_links


def get_html_by_url(url):
    """Возвращает html по ссылке"""

    headers ={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        html = response.text
        return html
    else:
        return 1


def parse_product_page(html):
    """Парсит информацию об одном продукте"""

    soup = BeautifulSoup(html, 'html.parser')

    product_data = {}

    # 1. Название товара
    og_description = soup.find('meta', {'property': 'og:description'})
    if og_description:
        product_data['name'] = og_description.get('content', '').strip()

    # 2. Цены - парсим из HTML структуры
    prices_wrapper = soup.find('div', class_='prices-wrapper')
    if prices_wrapper:
        # Основная цена (со скидкой или без)
        main_price_elem = prices_wrapper.find('div', class_='price font-bold font_mxs')
        if main_price_elem:
            price_value = main_price_elem.find('span', class_='price_value')
            if price_value:
                product_data['price_discount'] = int(price_value.get_text(strip=True).replace(' ', ''))

        # Цена без скидки (если есть скидка)
        discount_price_elem = prices_wrapper.find('div', class_='price discount')
        if discount_price_elem:
            price_value = discount_price_elem.find('span', class_='price_value')
            if price_value:
                product_data['price_original'] = int(price_value.get_text(strip=True).replace(' ', ''))
        else:
            # Если нет элемента скидки, то цена без скидки = основной цене
            if 'price_discount' in product_data:
                product_data['price_original'] = product_data['price_discount']

    # 3. Артикул
    art_div = soup.find('div', class_='properties__value darken properties__item--inline js-prop-value')
    if art_div:
        product_data['article'] = art_div.get_text(strip=True)

    # 4. Производитель
    manufacturer_span = soup.find('span', itemprop='name', string='Производитель')
    if manufacturer_span:
        manufacturer_td = manufacturer_span.find_parent('td')
        if manufacturer_td:
            next_td = manufacturer_td.find_next_sibling('td')
            if next_td:
                product_data['manufacturer'] = next_td.get_text(strip=True)

    # 5. Наличие товара
    stock_div = soup.find('div', class_='item-stock')
    if stock_div:
        stock_span = stock_div.find('span', class_='value')
        if stock_span:
            product_data['stock'] = stock_span.get_text(strip=True)

    # 6. Ссылка на товар - из canonical
    canonical_link = soup.find('link', {'rel': 'canonical'})
    if canonical_link:
        product_data['url'] = canonical_link.get('href', '').strip()

    return product_data


def get_data_from_card(url):
    html = get_html_by_url(url)

    result = parse_product_page(html)
    #print(result)
    return result


def get_data_from_request(request):
    links = scrape_all_product_links(request, 'https://magbo.ru')

    all_data = []
    for l in links:
        all_data.append(get_data_from_card(l))

    df = pd.DataFrame(all_data)
    df.to_csv('output.csv', index=False, encoding='utf-8')


if __name__ == '__main__':
    get_data_from_card('https://magbo.ru/catalog/detail/sistema-installyatsii-sole-dlya-podvesnogo-impulsnogo-unitaza-i-bide/')
    get_data_from_request('Биде Sole')