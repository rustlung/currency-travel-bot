import requests
from dotenv import load_dotenv
import os

load_dotenv()

access_key = os.getenv('CURRENCY_ACCESS_KEY')

def get_currency_rate(default_currency:str='USD', currencies:list[str]=["EUR", "GBP", "JPY"]):
    url ='https://api.exchangerate.host/live'
    params = {
        'access_key': os.getenv('CURRENCY_ACCESS_KEY'),
        'source': default_currency,
        'currencies': ','.join(currencies) if currencies else None
    }
    response = requests.get(url, params=params)
    data = response.json()
    return data

def convert_currency(amount:float, from_currency:str, to_currency:str):
    url = 'https://api.exchangerate.host/convert'
    params = {
        'access_key': access_key,
        'from': from_currency,
        'to': to_currency,
        'amount': amount
    }
    response = requests.get(url, params=params)
    data = response.json()
    return data

def get_all_supported_currencies():
    url = 'https://api.exchangerate.host/symbols'
    response = requests.get(url)
    data = response.json()
    return data

if __name__ == "__main__":
    print(convert_currency(100, "USD", "ZAR"))