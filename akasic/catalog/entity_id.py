"""
Unified 64-bit Entity Identifier module for Akasic-Hybrid.

Format:
  [ 16 bits: table_id ] [ 48 bits: row_offset ]
Enables zero-copy addressability across:
  - Relational columnar store (row_offset direct index in row-groups)
  - Graph CSR structure (row_offset vertex index in adjacency arrays)
  - Vector HNSW-LSM index (row_offset maps to HNSW node id via dense array)
"""

from typing import Tuple
import numpy as np

TABLE_ID_BITS = 16
OFFSET_BITS = 48

TABLE_ID_MASK = (1 << TABLE_ID_BITS) - 1
OFFSET_MASK = (1 << OFFSET_BITS) - 1
MAX_TABLE_ID = TABLE_ID_MASK
MAX_OFFSET = OFFSET_MASK


def pack_entity_id(table_id: int, offset: int) -> int:
    """Pack table_id (16 bits) and offset (48 bits) into a 64-bit integer."""
    if not (0 <= table_id <= MAX_TABLE_ID):
        raise ValueError(f"table_id {table_id} out of bounds [0, {MAX_TABLE_ID}]")
    if not (0 <= offset <= MAX_OFFSET):
        raise ValueError(f"offset {offset} out of bounds [0, {MAX_OFFSET}]")
    return int((table_id << OFFSET_BITS) | (offset & OFFSET_MASK))


def unpack_entity_id(entity_id: int) -> Tuple[int, int]:
    """Unpack a 64-bit entity ID into (table_id, offset)."""
    table_id = int((entity_id >> OFFSET_BITS) & TABLE_ID_MASK)
    offset = int(entity_id & OFFSET_MASK)
    return table_id, offset


def entity_table_id(entity_id: int) -> int:
    """Extract table_id from a 64-bit entity ID."""
    return int((entity_id >> OFFSET_BITS) & TABLE_ID_MASK)


def entity_offset(entity_id: int) -> int:
    """Extract offset from a 64-bit entity ID."""
    return int(entity_id & OFFSET_MASK)


def pack_entity_ids_vectorized(table_ids: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    """Vectorized packing of numpy arrays of table_ids and offsets into uint64 array."""
    t_arr = np.asarray(table_ids, dtype=np.uint64)
    o_arr = np.asarray(offsets, dtype=np.uint64)
    return (t_arr << np.uint64(OFFSET_BITS)) | (o_arr & np.uint64(OFFSET_MASK))


def unpack_entity_ids_vectorized(entity_ids: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized unpacking of uint64 entity IDs into (table_ids, offsets)."""
    e_arr = np.asarray(entity_ids, dtype=np.uint64)
    table_ids = (e_arr >> np.uint64(OFFSET_BITS)) & np.uint64(TABLE_ID_MASK)
    offsets = e_arr & np.uint64(OFFSET_MASK)
    return table_ids, offsets

