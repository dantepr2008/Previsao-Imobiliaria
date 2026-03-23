import requests
import sqlite3
from bs4 import BeautifulSoup
import pandas as pd
import re


link = "https://www.imobiliariamaciel.com.br"
conexao = sqlite3.connect("imoveis.db")
cursor = conexao.cursor()

cursor.execute('''
    CREATE TABLE IF NOT EXISTS links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        link TEXT UNIQUE
    )
''')

cursor.execute('''
    CREATE TABLE IF NOT EXISTS imovel (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        link TEXT UNIQUE,
        aluguel FLOAT,
        condominio FLOAT,
        iptu FLOAT,
        venda FLOAT,
        finalidade TEXT,
        quartos INTEGER,
        banheiros INTEGER,
        garagem INTEGER,
        area FLOAT
        
    )
''')

#função para extrair os links da página
class scrapping:
    def __init__(self, url, pagina, classe, cursor):
        self.url = url
        self.pagina = pagina
        self.classe = classe
        self.cursor = cursor

    def extrair_dados_imoveis(self):
        # 1. Busca os links que já salvamos no banco, MAS que ainda não foram raspados
        # (Isso evita raspar tudo de novo se o código der erro na metade)
        self.cursor.execute('''
                            SELECT link
                            FROM links
                            WHERE link NOT IN (SELECT link FROM imovel)
                            ''')
        links_para_raspar = self.cursor.fetchall()

        print(links_para_raspar)

        headers = {"User-Agent": "Mozilla/5.0"}

        for linha in links_para_raspar:
            link_imovel = linha[0]
            print(f"Acessando: {link_imovel}")

            response = requests.get(link_imovel, headers=headers)
            if response.status_code != 200:
                print(f"Erro ao acessar {link_imovel}")
                continue

            soup = BeautifulSoup(response.text, 'html.parser')

            # Variáveis padrão (caso o imóvel não tenha alguma delas)
            venda, aluguel, condominio, iptu = 0.0, 0.0, 0.0, 0.0

            # 2. PROCURANDO A CLASSE DOS VALORES
            # Note que no BeautifulSoup, para classes com espaços, podemos passar uma lista
            caixa_valores = soup.find('div', class_=['card-imo-radius', 'valores_imovel', 'd-lg-none'])

            if caixa_valores:
                # Aqui precisamos varrer o texto dentro da caixa para achar os valores
                # Como eu não vejo o HTML exato por dentro, vamos usar uma busca inteligente por texto:

                textos = caixa_valores.get_text(separator='|', strip=True).split('|')

                # Procura a palavra e pega o valor que vem logo em seguida
                for i, texto in enumerate(textos):
                    texto_min = texto.lower()

                    if 'venda' in texto_min:
                        # Pega o próximo item que costuma ser o valor
                        venda = limpar_moeda(textos[i + 1]) if i + 1 < len(textos) else 0.0

                    elif 'aluguel' in texto_min:
                        aluguel = limpar_moeda(textos[i + 1]) if i + 1 < len(textos) else 0.0

                    elif 'condomínio' in texto_min or 'condominio' in texto_min:
                        condominio = limpar_moeda(textos[i + 1]) if i + 1 < len(textos) else 0.0

                    elif 'iptu' in texto_min:
                        iptu = limpar_moeda(textos[i + 1]) if i + 1 < len(textos) else 0.0

            # --- DICA: Para pegar Quartos, Banheiros e Área ---
            # Geralmente eles não ficam na 'valores_imovel'. Você vai precisar inspecionar a
            # classe onde eles ficam (ex: algo como 'caracteristicas-imovel') e fazer algo parecido.
            quartos, banheiros, garagem, area = 0, 0, 0, 0.0

            # 3. SALVAR NA TABELA IMOVEL
            self.cursor.execute('''
                                INSERT INTO imovel (link, venda, aluguel, condominio, iptu, quartos, banheiros, garagem,
                                                    area)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                                ''', (link_imovel, venda, aluguel, condominio, iptu, quartos, banheiros, garagem, area))

            # Commita a cada imóvel salvo (assim se der erro, você não perde o que já fez)
            conexao.commit()

            # Dê um break aqui no primeiro teste para ver se pegou certo
            # break

        print("\nExtração finalizada!")

    def extrair_links(self):
        lista = []
        temp = []
        url = "https://www.imobiliariamaciel.com.br/"
        temp = self.extrair_links_pag()
        quant = len(temp)
        while(True):
            for i in range(0, len(temp)):
                temp[i] = url + temp[i]
            lista.extend(temp)
            self.pular_pagina()
            if len(temp) < quant:
                break
            temp = self.extrair_links_pag()

        for ele in lista:
            cursor.execute('''
            INSERT OR IGNORE INTO links (link) VALUES (?)
            ''', (ele,))
            conexao.commit()


    def extrair_links_pag(self):
        headers = {"User-Agent": "Mozilla/5.0"}

        response = requests.get(self.url + '&pag=' + f'{self.pagina}', headers=headers)
        if response.status_code != 200:
            print(f"Erro ao acessar! Status: {response.status_code}")
            return

        soup = BeautifulSoup(response.text, 'html.parser')

        anuncios = soup.find_all('div', class_=self.classe)

        for i in range(0, len(anuncios)):
            anuncios[i] = anuncios[i].find('a').get('href')

        return anuncios

    def limpar_moeda(self, texto):
        """Transforma 'R$ 350.000,00' em 350000.0"""
        if not texto:
            return 0.0
        # Pega só os números e a vírgula
        numeros = re.sub(r'[^\d,]', '', texto)
        # Troca a vírgula por ponto (formato americano)
        numeros = numeros.replace(',', '.')
        try:
            return float(numeros)
        except:
            return 0.0

    def pular_pagina(self):
        self.pagina += 1




url = scrapping("https://www.imobiliariamaciel.com.br/pesquisa-de-imoveis/?busca_free=&locacao_venda=V&valor_loc_min_input=0&valor_loc_max_input=0&valor_ven_min_input=0&valor_ven_max_input=0&id_cidade%5B%5D=3&id_tipo_imovel%5B%5D=8&dormitorio=&garagem=&finalidade=residencial&a_min=&a_max=&area_tipo=&vmi=&vma=",
                pagina=1,
                classe='carousel carousel-main',
                cursor=cursor)
url.extrair_dados_imoveis()
