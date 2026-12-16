"""Enrich orders without multiplying item, review or payment rows."""
import pandas as pd


def context(orders, read, archive):
    reviews = read('order_reviews', 'order_id review_score')
    reviews['review_score'] = pd.to_numeric(reviews.review_score)
    scores = reviews.groupby('order_id', as_index=False).review_score.mean()
    items = read('order_items', 'order_id product_id seller_id')
    products = read('products', 'product_id product_category_name')
    labels = pd.read_csv(archive.open('product_category_name_translation.csv'))
    sellers = read('sellers', 'seller_id seller_state')
    lines = (items.merge(products, how='left', validate='m:1')
             .merge(labels, how='left', validate='m:1')
             .merge(sellers, how='left', validate='m:1'))
    lines['category'] = lines.product_category_name_english.fillna(
        lines.product_category_name).fillna('Unknown')

    def distinct(series):
        return ' / '.join(sorted(set(series.dropna())))

    detail = lines.groupby('order_id', as_index=False).agg(
        categories=('category', distinct), seller_states=('seller_state', distinct))
    buyers = read('customers', 'customer_id customer_state')
    return (orders[['order_id','customer_id']].merge(buyers, how='left', validate='1:1')
            .drop(columns='customer_id').merge(detail, how='left', validate='1:1')
            .merge(scores, how='left', validate='1:1'))
