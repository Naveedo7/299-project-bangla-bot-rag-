import os
import json
import pandas as pd

# The folder where your 10,000+ Kaggle JSON files are sitting
dataset_folder = "kaggle_data"

# Lists to hold the data for our new CSV
csv_data = []

# Open the JSONL file to prepare for AI training
with open("train.jsonl", "w", encoding="utf-8") as outfile:
    
    # Loop through every single file in the Kaggle folder
    for filename in os.listdir(dataset_folder):
        if filename.endswith(".json"):
            file_path = os.path.join(dataset_folder, filename)
            
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
                # 1. Extract ONLY the idiom, literal, and metaphorical meanings
                idiom = data.get("idiom", "").strip()
                literal = data.get("literal_meaning", "").strip()
                metaphorical = data.get("figurative_meaning_bn", "").strip()
                
                # Skip files if they are missing the idiom entirely
                if not idiom:
                    continue
                
                # 2. Format the strict two-part output meaning
                bot_reply = f"আক্ষরিক অর্থ: {literal}\nভাবার্থ: {metaphorical}"
                
                # 3. Save for the Streamlit CSV
                csv_data.append({"Input": idiom, "Output": bot_reply})
                
                # 4. Save for the MLX train.jsonl
                conversation = {
                    "messages": [
                        {"role": "system", "content": "You are a strict Bengali language expert. Provide ONLY the literal and metaphorical meaning."},
                        {"role": "user", "content": idiom},
                        {"role": "assistant", "content": bot_reply}
                    ]
                }
                outfile.write(json.dumps(conversation, ensure_ascii=False) + "\n")

# Convert the list to a Pandas DataFrame and overwrite your old CSV
df = pd.DataFrame(csv_data)
df.to_csv("Dataset_Proverbs.csv", index=False, encoding="utf-8")

print(f"✅ Successfully processed {len(csv_data)} idioms!")
print("✅ Created new Dataset_Proverbs.csv (Clean, no examples)")
print("✅ Created new train.jsonl for MLX training")