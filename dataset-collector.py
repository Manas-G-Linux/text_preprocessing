import requests
from bs4 import BeautifulSoup
import pandas as pd
from sklearn.preprocessing import OneHotEncoder
import numpy as np


def preprocess_document(document):
    stop_words = {'a', 'an', 'the'}
    tokenized = []
    for sentence in document:
        tokens = [word for word in sentence.lower().split() if word not in stop_words]
        tokenized.append(tokens)
    return tokenized


# URL for a Wikipedia page
url = "https://en.wikipedia.org/wiki/Web_scraping"

# Headers to mimic a browser
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

response = requests.get(url, headers=headers)

reviews = []
if response.status_code == 200:
    soup = BeautifulSoup(response.content, 'html.parser')

    # Find paragraphs in the content
    content_div = soup.find('div', {'id': 'mw-content-text'})
    if content_div:
        paragraphs = content_div.find_all('p')
        for p in paragraphs:
            text = p.get_text(strip=True)
            
            reviews.append({'review_text': text.lower()})  #to lowercase

else:
    print(f"Failed to fetch the page: {response.status_code}")

# Keep only 100 reviews (or paragraphs)
reviews = reviews[:100]
low = [review['review_text'] for review in reviews]
punctuation = '''!()-[];:',",<>./?@#$%^&*_~'''
for i, review in enumerate(low):
    for char in review:
        if char in punctuation:
            review = review.replace(char, "")
    low[i] = review

# Update the reviews with cleaned text
for i, cleaned in enumerate(low):
    reviews[i]['review_text'] = cleaned

# Tokenize the cleaned paragraphs
tokens = preprocess_document(low)
print(tokens)

# Create DataFrame
df = pd.DataFrame(reviews)

# Save to CSV
df.to_csv('wikipedia_scraped.csv', index=False)

print(f"Collected {len(low)} paragraphs and saved to wikipedia_scraped.csv")
