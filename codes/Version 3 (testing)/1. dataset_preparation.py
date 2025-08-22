# 1. dataset_preparation.py (Revised for new paths and clarity)
import os
import pandas as pd
from Bio import SeqIO
import subprocess
import numpy as np
import re
import json
from itertools import product

# --- Configuration Constants ---
# --- CHANGE: Updated folder names and paths as per your new structure ---
DATASET_ROOT_FOLDER = r"E:\1. miRNA-RNA-Deep-Learning-Model\dataset"
MIRNA_FOLDER_NAME = "miRNA_dataset"
AFFINITY_FOLDER_NAME = "affinity_score"
CONSERVATION_FOLDER_NAME = "conservation_score"
RRE_FOLDER_NAME = "target" # Target is the RRE
REV_FOLDER_NAME = "competitor" # Competitor is the REV
PREPARED_DATASET_FOLDER_NAME = "prepared_dataset"

# Paths now point directly to the 'select' subfolder for each data type
MIRNA_DATA_DIR = os.path.join(DATASET_ROOT_FOLDER, MIRNA_FOLDER_NAME, 'select')
AFFINITY_DATA_DIR = os.path.join(DATASET_ROOT_FOLDER, AFFINITY_FOLDER_NAME, 'select')
CONSERVATION_DATA_DIR = os.path.join(DATASET_ROOT_FOLDER, CONSERVATION_FOLDER_NAME, 'select')
RRE_DATA_DIR = os.path.join(DATASET_ROOT_FOLDER, RRE_FOLDER_NAME, 'select')
REV_DATA_DIR = os.path.join(DATASET_ROOT_FOLDER, REV_FOLDER_NAME, 'select')
PREPARED_DATASET_DIR = os.path.join(DATASET_ROOT_FOLDER, PREPARED_DATASET_FOLDER_NAME)

os.makedirs(PREPARED_DATASET_DIR, exist_ok=True)

# Filtering Criteria
SEQUENCE_LENGTH_MIN = 20
SEQUENCE_LENGTH_MAX = 70
GC_CONTENT_MIN = 0.30
GC_CONTENT_MAX = 0.80
AFFINITY_THRESHOLD = 0.6

# --- Helper Functions ---
def calculate_gc_content(sequence):
    if not sequence: return 0
    gc_count = sequence.upper().count('G') + sequence.upper().count('C')
    return gc_count / len(sequence)

def predict_structure(sequence):
    """Calculates dg and structure using RNAfold."""
    try:
        result = subprocess.run(['RNAfold'], input=sequence, capture_output=True, text=True, check=True, encoding='utf-8')
        output_lines = result.stdout.strip().split('\n')
        if len(output_lines) >= 2:
            structure_line = output_lines[1].split(' ')[0]
            match = re.search(r'\(\s*([-+]?\d+\.\d+)\)', output_lines[1])
            dg = float(match.group(1)) if match else 0.0
            return structure_line, dg
        return None, None
    except Exception as e:
        # Suppress RNAfold errors for invalid sequences if they are common
        # print(f"RNAfold error for sequence {sequence}: {e}")
        return None, None

def encode_structure_dot_bracket(structure):
    mapping = {'.': 0, '(': 1, ')': -1}
    return [mapping.get(char, 0) for char in structure]

def _get_files_in_folder(folder_path, extensions):
    if not os.path.exists(folder_path):
        print(f"Warning: Folder not found: {folder_path}. Skipping.")
        return []
    return [os.path.join(folder_path, f) for f in os.listdir(folder_path) if any(f.lower().endswith(ext) for ext in extensions)]

# --- Data Loading Functions ---
def load_data_from_fasta(folder_path):
    data_dict = {}
    for filepath in _get_files_in_folder(folder_path, ['.fasta', '.fa', '.txt']):
        try:
            for record in SeqIO.parse(filepath, "fasta"):
                data_dict[record.id] = str(record.seq).replace('T', 'U')
        except Exception as e:
            print(f"Error loading FASTA file {filepath}: {e}")
    return data_dict

def load_affinity_or_conservation(folder_path, id_col, score_col):
    """Generic function to load scores from text files."""
    data_dict = {}
    for filepath in _get_files_in_folder(folder_path, ['.txt', '.tsv', '.csv']):
        try:
            sep = '\t' if filepath.lower().endswith(('.txt', '.tsv')) else ','
            df = pd.read_csv(filepath, sep=sep, comment='#', low_memory=False)
            df.columns = [col.lower().strip() for col in df.columns]
            if id_col not in df.columns or score_col not in df.columns: continue
            df[score_col] = pd.to_numeric(df[score_col], errors='coerce').dropna()
            for _, row in df.iterrows():
                key = str(row[id_col])
                score = float(row[score_col])
                data_dict[key] = max(data_dict.get(key, 0.0), score)
        except Exception as e:
            print(f"Error loading score file {filepath}: {e}")
    return data_dict

# --- Main Dataset Preparation Function ---
def prepare_dataset():
    print("--- Starting Dataset Preparation ---")
    
    # 1. Load all source data from 'select' folders
    print("Step 1: Loading all source files...")
    all_mirnas = load_data_from_fasta(MIRNA_DATA_DIR)
    all_rre = load_data_from_fasta(RRE_DATA_DIR)
    all_rev = load_data_from_fasta(REV_DATA_DIR)
    affinity = load_affinity_or_conservation(AFFINITY_DATA_DIR, 'mirna', 'interaction_score')
    conservation = load_affinity_or_conservation(CONSERVATION_DATA_DIR, 'mir family', 'pct')
    
    print(f"  Loaded {len(all_mirnas)} total miRNAs.")
    print(f"  Loaded {len(all_rre)} total RREs (targets).")
    print(f"  Loaded {len(all_rev)} total REVs (competitors).")
    print(f"  Loaded {len(affinity)} affinity scores.")
    print(f"  Loaded {len(conservation)} conservation scores.")

    # 2. Pre-process and filter miRNAs
    print("\nStep 2: Pre-processing and filtering miRNAs...")
    processed_mirnas = []
    for mirna_id, mirna_seq in all_mirnas.items():
        if not (SEQUENCE_LENGTH_MIN <= len(mirna_seq) <= SEQUENCE_LENGTH_MAX): continue
        gc = calculate_gc_content(mirna_seq)
        if not (GC_CONTENT_MIN <= gc <= GC_CONTENT_MAX): continue
        
        structure, dg = predict_structure(mirna_seq)
        if structure is None: continue
        
        # --- KEY ASSUMPTIONS ---
        # Get affinity score, default to 0.0 for unknown miRNAs.
        affinity_score = affinity.get(mirna_id, 0.0)
        label = 1 if affinity_score > AFFINITY_THRESHOLD else 0
        
        # Look up conservation score by family name (e.g., 'mir-21'), default to 0.0 if not found.
        mirna_family = 'mir-' + mirna_id.split('-')[2] if 'mir-' in mirna_id.lower() else ''
        conservation_score = conservation.get(mirna_family, 0.0)
        
        processed_mirnas.append({
            'mirna_id': mirna_id,
            'sequence': mirna_seq,
            'gc_content': gc,
            'dg': dg,
            'structure_vector': json.dumps(encode_structure_dot_bracket(structure)),
            'affinity': affinity_score,
            'label': label,
            'conservation': conservation_score
        })
    
    print(f"  {len(processed_mirnas)} miRNAs passed pre-processing filters.")

    # 3. Create all possible combinations
    print("\nStep 3: Creating all possible (miRNA x RRE x REV) combinations...")
    
    # This approach can consume a lot of memory. If it crashes, reduce the number of
    # RREs or REVs in your 'select' folders for initial testing.
    combinations = product(processed_mirnas, all_rre.items(), all_rev.items())
    
    final_data = []
    for mirna_data, (rre_id, rre_seq), (rev_id, rev_seq) in combinations:
        row = mirna_data.copy()
        row.update({
            'rre_id': rre_id,
            'rre_sequence': rre_seq,
            'rev_id': rev_id,
            'rev_sequence': rev_seq,
        })
        final_data.append(row)

    df = pd.DataFrame(final_data)

    print("\n--- Dataset Preparation Summary ---")
    print(f"Total unique miRNAs after filtering: {len(processed_mirnas)}")
    print(f"Total combinations generated (rows in final dataset): {len(df)}")

    if not df.empty:
        print("\nClass Distribution in Final Dataset:")
        print(df['label'].value_counts())
        
        output_path = os.path.join(PREPARED_DATASET_DIR, "prepared_miRNA_RRE_dataset.csv")
        df.to_csv(output_path, index=False)
        print(f"\nDataset saved successfully to {output_path}")
    else:
        print("\nWARNING: Resulting dataset is empty. Check your input files and filters.")

    return df

if __name__ == "__main__":
    prepare_dataset()