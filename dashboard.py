from pathlib import Path
import json
import pandas as pd


def build(folder):
    data = {}
    for name in ('Queue','Sellers','Delivery','Cancellations','SimulatedRefunds'):
        frame = pd.read_csv(folder / f'{name}.csv')
        data[name] = json.loads(frame.to_json(orient='records'))
    template = Path(__file__).with_name('dashboards').joinpath('review.html').read_text()
    payload = json.dumps(data, allow_nan=False).replace('<', r'\u003c')
    (folder / 'Review.html').write_text(template.replace('/*DATA*/',payload))


if __name__ == '__main__':
    build(Path(__file__).resolve().parent / 'reports')
