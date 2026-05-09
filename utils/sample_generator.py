import os
import secrets

SAMPLE_DIR = 'sample_data'

FAMILIES = [
    'Adialer.C', 'Agent.FYI', 'Allaple.A', 
    'Alueron.gen', 'Fakerean', 'Lolyda.AA1', 
    'Obfuscator', 'Trojan.Downloader', 'Ransom.WannaCry', 'Spyware.Zbot'
]

def generate_samples():
    if not os.path.exists(SAMPLE_DIR):
        os.makedirs(SAMPLE_DIR)
        
    # Generate 12 mock files
    existing = os.listdir(SAMPLE_DIR)
    if len([f for f in existing if f.endswith('.bytes') or f.endswith('.bin')]) >= 10:
        return
        
    for i in range(12):
        family = secrets.choice(FAMILIES)
        ext = secrets.choice(['.bytes', '.bin'])
        filename = f"sample_{family}_{secrets.token_hex(4)}{ext}"
        filepath = os.path.join(SAMPLE_DIR, filename)
        
        # Random size between 100KB and 2MB
        size = secrets.randbelow(1900000) + 100000
        
        # Generate some synthetic structured bytes
        with open(filepath, 'wb') as f:
            # We don't need to write the full 2MB to disk to save space and I/O during demo,
            # but to be realistic we write actual bytes. Let's just write 50KB to 500KB to be fast.
            real_size = secrets.randbelow(450000) + 50000
            f.write(os.urandom(real_size))
            
    print(f"Generated {len(os.listdir(SAMPLE_DIR))} sample files in /{SAMPLE_DIR}")
