"""
Fitxer d'exemple per provar l'aplicació GICAR Login Tester
Crea un fitxer Excel d'exemple amb diferents tipus de proves
"""

import pandas as pd
from pathlib import Path

def create_sample_excel():
    """Crea un fitxer Excel d'exemple"""
    
    # Dades d'exemple
    sample_data = {
        'id': [
            'TEST_001',
            'TEST_002', 
            'TEST_003',
            'TEST_004',
            'TEST_005',
            'TEST_006'
        ],
        'nom aplicació': [
            'Portal Empleats GICAR',
            'Aplicació Recursos Humans',
            'Sistema de Gestió Documental',
            'Intranet Administrativa',
            'Plataforma Formació',
            'Sistema Comptabilitat'
        ],
        'url': [
            'https://portal.gicar.cat/login',
            'https://rrhh.gicar.cat/auth',
            'https://documents.gicar.cat/signin',
            'https://intranet.gicar.cat/login',
            'https://formacio.gicar.cat/auth',
            'https://comptes.gicar.cat/login'
        ],
        'autentificació': [
            'gicar',
            'gicar', 
            'gicar',
            'gicar',
            'local',
            'gicar'
        ],
        'resultat': [
            '',
            '',
            '',
            '',
            '',
            ''
        ]
    }
    
    # Crear DataFrame
    df = pd.DataFrame(sample_data)
    
    # Guardar fitxer
    output_path = Path("input.xlsx")
    df.to_excel(output_path, index=False)
    
    print(f"✅ Fitxer Excel d'exemple creat: {output_path}")
    print(f"   - {len(df)} tests d'exemple")
    print(f"   - {sum(1 for auth in df['autentificació'] if auth.lower() == 'gicar')} tests GICAR")
    
    return output_path

if __name__ == "__main__":
    create_sample_excel()
