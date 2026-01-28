# My Handmade Clothes Store

Small handmade clothing pieces, carefully stitched with love.  
This is a simple Flask website to display, add to cart, and purchase the items.

## Features

- Display products (name, description, price, image)  
- Product detail page  
- Shopping cart  
- Checkout with Stripe  
- User authentication (Login/Register)  
- Add and remove items from cart  

## Technologies

Python, Flask, Flask-SQLAlchemy, Flask-Login, Flask-Bcrypt, Stripe API, HTML, CSS  

## How to run

1. Create virtual environment:  python -m venv venv
2. Activate it:  source venv/bin/activate   # Linux/Mac
venv\Scripts\activate      # Windows
3. Install dependencies:  pip install -r requirements.txt
4. Set Stripe API key (example):  export STRIPE_API_KEY=“your_key”   # Linux/Mac
set STRIPE_API_KEY=“your_key”      # Windows
5. Create database:  python from app import db  db.create_all() exit()
6. Run the app: python app.py
7. Open in browser: `http://127.0.0.1:5000`  

## License

Personal project
