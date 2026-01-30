import requests
import os
from pathlib import Path
from urllib.parse import urljoin, urlparse
import time

class AgriPDFDownloader:
    def __init__(self, output_dir="data/raw"):
        self.output_dir = output_dir
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
    
    def download_pdf(self, url, filename=None):
       
        try:
            print(f"📥 Téléchargement: {url}")
            
            response = requests.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            if not filename:
                filename = os.path.basename(urlparse(url).path)
            
            if not filename.endswith('.pdf'):
                filename += '.pdf'
            
            filepath = os.path.join(self.output_dir, filename)
            
            with open(filepath, 'wb') as f:
                f.write(response.content)
            
            print(f"   ✓ Sauvegardé: {filepath}")
            return True
            
        except Exception as e:
            print(f"   ✗ Erreur: {e}")
            return False
    
    def download_sample_docs(self):
        """Télécharge des documents d'exemple depuis des sources publiques"""
        
        print("\n Téléchargement de documents agricoles d'exemple\n")
        
        sample_pdfs = [
            {
                'url': 'https://www.fao.org/3/i3765f/i3765f.pdf',
                'name': 'fao_gestion_eau_agriculture.pdf'
            },
            {
                'url': 'https://www.fao.org/3/ca2953fr/ca2953fr.pdf',
                'name': 'fao_agriculture_durable.pdf'
            },
        ]
        
        success_count = 0
        
        for doc in sample_pdfs:
            if self.download_pdf(doc['url'], doc['name']):
                success_count += 1
            time.sleep(1)  
        
        print(f"\n {success_count}/{len(sample_pdfs)} documents téléchargés avec succès")
        print(f"Dossier: {self.output_dir}")
        
        return success_count
    
    def download_from_url_list(self, urls):
        """Télécharge une liste d'URLs"""
        print(f"\n Téléchargement de {len(urls)} documents\n")
        
        success_count = 0
        for i, url in enumerate(urls, 1):
            print(f"[{i}/{len(urls)}] ", end="")
            if self.download_pdf(url):
                success_count += 1
            time.sleep(1)
        
        print(f"\n {success_count}/{len(urls)} téléchargés")
        return success_count



MOROCCAN_AGRI_URLS = [
    
    'https://www.onssa.gov.ma/path/to/document.pdf',
]


def main():
    print("=" * 60)
    print("   Téléchargeur de Documents Agricoles - AgriGPT")
    print("=" * 60)
    
    downloader = AgriPDFDownloader()
    
    print("\nOptions:")
    print("1. Télécharger des documents d'exemple FAO (recommandé pour tester)")
    print("2. Télécharger depuis une liste d'URLs personnalisée")
    print("3. Quitter")
    
    choice = input("\nVotre choix (1-3): ").strip()
    
    if choice == "1":
        downloader.download_sample_docs()
        print("\n Ces documents sont en français et couvrent l'agriculture générale.")
        print("   Pour des documents marocains spécifiques, visitez:")
        print("   - https://www.onssa.gov.ma")
        print("   - https://www.agriculture.gov.ma")
        print("   - https://www.inra.org.ma")
    
    elif choice == "2":
        if MOROCCAN_AGRI_URLS:
            downloader.download_from_url_list(MOROCCAN_AGRI_URLS)
        else:
            print("\n  Aucune URL configurée.")
            print("   Éditez la liste MOROCCAN_AGRI_URLS dans le script.")
            print("\n   Ou ajoutez manuellement vos URLs:")
            
            urls = []
            print("\n   Entrez les URLs (ligne vide pour terminer):")
            while True:
                url = input("   URL: ").strip()
                if not url:
                    break
                urls.append(url)
            
            if urls:
                downloader.download_from_url_list(urls)
    
    elif choice == "3":
        print("\n À bientôt!")
    
    else:
        print("\n Choix invalide")
    
    print("\n" + "=" * 60)
    print(f" Documents sauvegardés dans: {downloader.output_dir}")
    print(" Prochaine étape: python src/ingestion.py")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()