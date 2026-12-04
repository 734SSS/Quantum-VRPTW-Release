"""Strict, lossless CSV loading. No OR-Tools dependency in this module."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from collections import Counter
import csv
import hashlib

SCALE = 100  # hundredths of seconds / hundredths of metres; no rounding
HORIZON = 28800 * SCALE
CAPACITY = 37000
MAX_VEHICLES = 7


def exact(value, scale=1):
    try:
        number = Decimal(value)
        scaled = number * scale
        if not number.is_finite() or scaled != scaled.to_integral_value() or number < 0:
            raise ValueError(f'Nonnegative exact number required: {value}')
        return int(scaled)
    except InvalidOperation as exc:
        raise ValueError(f'Invalid number: {value}') from exc


@dataclass(frozen=True)
class Node:
    id: int
    original_id: int
    kind: str
    service: int
    weight: int
    ready: int
    due: int


@dataclass
class Data:
    nodes: list
    distance: list
    time: list
    audit: dict


def read_dicts(path, expected):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != expected:
            raise ValueError(f'{path}: expected columns {expected}, got {reader.fieldnames}')
        rows = list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError(f'{path}: ragged CSV rows')
    return rows


def matrix(path, size):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.reader(stream))
    if len(rows) != size or any(len(row) != size for row in rows):
        raise ValueError(f'{path}: expected headerless {size}x{size} matrix')
    values = [[exact(v, SCALE) for v in row] for row in rows]
    if any(values[i][i] != 0 for i in range(size)):
        raise ValueError(f'{path}: nonzero diagonal')
    return values


def load_data(directory):
    directory = Path(directory)
    names = ['customers_clean.csv', 'distance_clean.csv', 'time_clean.csv', 'node_id_mapping.csv']
    hashes = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in names}
    rows = read_dicts(directory / names[0], ['id','stop_type','Stop Duration','weight','Arr','Due'])
    mapping = read_dicts(directory / names[3], ['original_id','new_id','stop_type'])
    if len(rows) != 48 or len(mapping) != 48:
        raise ValueError('Exactly 48 nodes and mapping rows required')
    nodes = []
    for i, (row, mapped) in enumerate(zip(rows, mapping)):
        if exact(row['id']) != i or exact(mapped['new_id']) != i or mapped['stop_type'] != row['stop_type']:
            raise ValueError(f'ID/order/type mismatch at row {i}')
        node = Node(i, exact(mapped['original_id']), row['stop_type'], exact(row['Stop Duration'], SCALE),
                    exact(row['weight']), exact(row['Arr'], SCALE), exact(row['Due'], SCALE))
        if not 0 <= node.ready <= node.due <= HORIZON:
            raise ValueError(f'Invalid window at node {i}')
        nodes.append(node)
    if len({n.original_id for n in nodes}) != 48:
        raise ValueError('Duplicate original IDs')
    if Counter(n.kind for n in nodes) != {'Depot':1, 'Delivery':33, 'Pickup':14}:
        raise ValueError('Expected one depot, 33 deliveries, 14 pickups; CS not allowed')
    if (nodes[0].kind, nodes[0].service, nodes[0].weight, nodes[0].ready, nodes[0].due) != ('Depot',0,0,0,HORIZON):
        raise ValueError('Unexpected depot definition')
    distance, times = matrix(directory / names[1],48), matrix(directory / names[2],48)
    audit = {'sha256':hashes, 'counts':dict(Counter(n.kind for n in nodes)),
             'matrix_shape':[48,48], 'distance_asymmetric_pairs':sum(distance[i][j]!=distance[j][i] for i in range(48) for j in range(i)),
             'time_asymmetric_pairs':sum(times[i][j]!=times[j][i] for i in range(48) for j in range(i)),
             'scaling':SCALE, 'time_unit':'seconds since 08:00', 'weight_unit':'lbs', 'distance_unit':'metres',
             'units_evidence': 'Paper p.5 Table I: 08:00-16:00 and 37000 lbs. Depot Due=28800 seconds. ORS directions: duration seconds, distance metres. CSV lacks explicit unit metadata; API provenance and numeric consistency support this interpretation.',
             'alignment':'Headerless matrices: row/column k is cleaned ID k; mapping records original IDs. Stage 1 retained original ID 0 then 13..59 in ascending source order.'}
    return Data(nodes,distance,times,audit)
