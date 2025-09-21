import cloudscraper
from bs4 import BeautifulSoup
import json
from datetime import datetime
import os

class NovelUpdatesRankingScraper:
    def __init__(self, config=None):
        if config is None:
            config = {}
        self.config = {
            'base_url': 'https://www.novelupdates.com',
            'rankings_url': 'https://www.novelupdates.com/series-ranking/?rank=week',
            'data_folder': 'novelRankingHistory',
            'novels_to_scrape': 100,
            'max_history_days': 30,
            **config,
        }
        self.scraper = cloudscraper.create_scraper()
        os.makedirs(self.config['data_folder'], exist_ok=True)

    def scrape_rankings(self, count):
        print(f"🔍 Scraping Novel Updates top {count} popular rankings...")
        try:
            response = self.scraper.get(self.config['rankings_url'])
            response.raise_for_status()
        except Exception as e:
            print(f"❌ Error scraping rankings: {e}")
            raise

        soup = BeautifulSoup(response.content, 'html.parser')
        novels = []

        for index, element in enumerate(soup.select('.search_main_box_nu')):
            if index >= count:
                break

            rank = index + 1
            title_element = element.select_one('.search_title a')
            title = title_element.text.strip() if title_element else ''
            relative_url = title_element['href'] if title_element else ''
            url = self.config['base_url'] + relative_url if relative_url and not relative_url.startswith('http') else relative_url
            rating = element.select_one('.search_ratings').text.strip() if element.select_one('.search_ratings') else 'N/A'
            genres = [genre.text.strip() for genre in element.select('.search_genre a')]

            if title:
                novels.append({
                    'rank': rank,
                    'title': title,
                    'url': url,
                    'rating': rating,
                    'genres': genres
                })

        print(f"✅ Scraped {len(novels)} novels")
        return novels

    def load_previous_data(self):
        data_folder = self.config['data_folder']
        files = [f for f in os.listdir(data_folder) if f.endswith('.json')]
        if not files:
            return [], None
        latest_file = max(files)
        filepath = os.path.join(data_folder, latest_file)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f), filepath
        except (json.JSONDecodeError, FileNotFoundError):
            return [], None

    def save_data(self, data):
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        filename = os.path.join(self.config['data_folder'], f"novel_rankings_{timestamp}.json")
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        return filename

    def find_new_novels(self, current_novels, previous_novels=None):
        if previous_novels is None:
            previous_novels = []
        previous_titles = {n['title'] for n in previous_novels}
        return [novel for novel in current_novels if novel['title'] not in previous_titles]

    def run(self, novels_to_scrape=None):
        if novels_to_scrape is None:
            novels_to_scrape = self.config['novels_to_scrape']
        
        try:
            current_novels = self.scrape_rankings(novels_to_scrape)
            history, latest_filepath = self.load_previous_data()
            
            today = datetime.now().strftime('%Y-%m-%d')
            
            todays_data = next((entry for entry in history if entry['date'] == today), None)
            if todays_data:
                print('📅 Already scraped today. Showing current data...')
                self.display_results(todays_data['novels'], [], novels_to_scrape, latest_filepath)
                return

            previous_novels = history[-1]['novels'] if history else []
            new_novels = self.find_new_novels(current_novels, previous_novels)
            
            for novel in current_novels:
                novel['isNew'] = any(new_novel['title'] == novel['title'] for new_novel in new_novels)

            history.append({'date': today, 'novels': current_novels})
            
            if len(history) > self.config['max_history_days']:
                history = history[-self.config['max_history_days']:]
            
            saved_filepath = self.save_data(history)
            self.display_results(current_novels, new_novels, novels_to_scrape, saved_filepath)
            
        except Exception as e:
            print(f"❌ Scraper failed: {e}")

    def display_results(self, novels, new_novels, scraped_count, data_filepath):
        print(f"\n📊 NOVEL UPDATES - POPULAR RANKINGS (Top {scraped_count})")
        print('=' * 60)
        
        if new_novels:
            print(f"\n🆕 NEW NOVELS IN TOP {scraped_count} ({len(new_novels)} found):")
            print('-' * 40)
            for novel in new_novels:
                print(f"#{novel['rank']} - {novel['title']}")
                print(f"   Rating: {novel['rating']} | Genres: {', '.join(novel['genres'])}")
                print(f"   URL: {novel['url']}\n")
        else:
            print(f"\n✨ No new novels in top {scraped_count} since last check.")

        print('\n📈 CURRENT TOP 10:')
        print('-' * 40)
        for novel in novels[:10]:
            new_tag = ' 🆕' if novel.get('isNew') else ''
            print(f"#{novel['rank']} - {novel['title']}{new_tag}")
            print(f"   Rating: {novel['rating']} | Genres: {', '.join(novel['genres'][:3])}")

        print(f"\n📅 Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        if data_filepath:
            print(f"💾 Data saved to: {data_filepath}")

    def show_history(self, days=7):
        history, _ = self.load_previous_data()
        recent_history = history[-days:]
        
        print(f"\n📊 RANKING HISTORY (Last {days} days):")
        print('=' * 50)
        
        for entry in recent_history:
            print(f"\n📅 {entry['date']}:")
            print(f"   Top novel: {entry['novels'][0]['title'] if entry['novels'] else 'N/A'}")
            print(f"   Total novels tracked: {len(entry['novels'])}")

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Scrape novel rankings from Novel Updates.')
    parser.add_argument('--count', type=int, help='Number of novels to scrape.')
    args = parser.parse_args()

    scraper = NovelUpdatesRankingScraper()
    scraper.run(novels_to_scrape=args.count)
