import json
import sys
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import re
import unicodedata
from urllib.parse import quote


def slugify(s: str) -> str:
    if not s:
        return ''
    s = str(s).strip().lower()
    # remove accents
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    # remove invalid chars
    s = re.sub(r'[^a-z0-9\s-]', '', s)
    # spaces to hyphens
    s = re.sub(r'\s+', '-', s)
    s = re.sub(r'-+', '-', s)
    return s


def normalize_text(s: str) -> str:
    if not s:
        return ''
    s = str(s).strip().lower()
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    return s

BODY_TYPE_CODES = {
    normalize_text('Hatch'): '479344',
    normalize_text('Sedã'): '452758',
    normalize_text('Sedan'): '452758',
    normalize_text('SUV'): '452759',
    normalize_text('Pick-Up'): '452756',
    normalize_text('Pickup'): '452756',
    normalize_text('Pick Up'): '452756',
    normalize_text('Minivan'): '452753',
    normalize_text('Monovolume'): '452752',
    normalize_text('Furgão'): '452750',
    normalize_text('Furgao'): '452750',
    normalize_text('Van'): '452755',
    normalize_text('Off-Road'): '452754',
    normalize_text('Off Road'): '452754',
}


def format_int_br(value: int) -> str:
    return f"{value:,}".replace(',', '.')


# Variáveis globais
parar_scraping = False
dados_carros = []

def criar_driver_headless():
    options = Options()
    options.headless = True  # Modo invisível

    # Adicionar argumentos para melhor compatibilidade
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')

    # Configurações específicas para Windows
    options.set_preference("dom.webdriver.enabled", False)
    options.set_preference('useAutomationExtension', False)

    try:
        service = Service()  # Deixa o Selenium encontrar o geckodriver automaticamente
        driver = webdriver.Firefox(service=service, options=options)
        return driver
    except Exception as e:
        logar(f"❌ Erro ao criar driver Firefox: {e}")
        logar("💡 Verifique se Firefox e GeckoDriver estão instalados")
        raise

def logar(mensagem):
    # Remover emojis para compatibilidade Windows CP1252
    mensagem_limpa = mensagem.encode('ascii', 'ignore').decode('ascii')
    print(f"[SCRAPER] {mensagem_limpa}")

def should_stop():
    return parar_scraping

def add_dado(dado):
    dados_carros.append(dado)
    try:
        # Emite evento incremental para streaming em tempo real
        print("EVENT_JSON:" + json.dumps(dado, ensure_ascii=False))
        sys.stdout.flush()
    except Exception:
        pass

def scraping_olx(filtros):
    try:
        options = Options()
        options.headless = True
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        driver = webdriver.Firefox(service=Service(), options=options)

        # Gerar URL da OLX baseada nos filtros
        cidade = (filtros.get("cidade") or "belo-horizonte").strip().lower().replace(" ", "-")
        # limpar caracteres especiais para slug
        cidade = ''.join(ch for ch in cidade if ch.isalnum() or ch == '-')
        sub_cidade = f"/grande-belo-horizonte/{cidade}" if cidade and cidade != "belo-horizonte" else ""

        base = f"https://www.olx.com.br/autos-e-pecas/carros-vans-e-utilitarios/estado-mg/belo-horizonte-e-regiao{sub_cidade}"
        filtros_url = []

        modelo_slug = slugify(filtros.get("modelo") or '')
        carroceria_slug = slugify(filtros.get("carroceria") or '')

        # If no brand provided but carroceria is, use /carroceria/ path
        if not filtros.get("marca") and carroceria_slug:
            base = f"https://www.olx.com.br/autos-e-pecas/carros-vans-e-utilitarios/{carroceria_slug}/estado-mg/belo-horizonte-e-regiao{sub_cidade}"
        elif filtros.get("marca"):
            marca_slug = slugify(filtros.get("marca"))
            # Support /marca/modelo/carroceria, /marca/modelo, /marca/carroceria, /marca
            if modelo_slug and carroceria_slug:
                base = f"https://www.olx.com.br/autos-e-pecas/carros-vans-e-utilitarios/{marca_slug}/{modelo_slug}/{carroceria_slug}/estado-mg/belo-horizonte-e-regiao{sub_cidade}"
            elif modelo_slug:
                base = f"https://www.olx.com.br/autos-e-pecas/carros-vans-e-utilitarios/{marca_slug}/{modelo_slug}/estado-mg/belo-horizonte-e-regiao{sub_cidade}"
            elif carroceria_slug:
                # Some OLX URLs use body type as the second segment (e.g. /honda/pick-up/)
                base = f"https://www.olx.com.br/autos-e-pecas/carros-vans-e-utilitarios/{marca_slug}/{carroceria_slug}/estado-mg/belo-horizonte-e-regiao{sub_cidade}"
            else:
                base = f"https://www.olx.com.br/autos-e-pecas/carros-vans-e-utilitarios/{marca_slug}/estado-mg/belo-horizonte-e-regiao{sub_cidade}"

        if filtros.get("precoMin") or filtros.get("preco_min"):
            filtros_url.append(f"ps={filtros.get('precoMin', filtros.get('preco_min'))}")
        if filtros.get("precoMax") or filtros.get("preco_max"):
            filtros_url.append(f"pe={filtros.get('precoMax', filtros.get('preco_max'))}")
        if filtros.get("anoMin") or filtros.get("ano_min"):
            filtros_url.append(f"rs={filtros.get('anoMin', filtros.get('ano_min'))}")
        if filtros.get("anoMax") or filtros.get("ano_max"):
            filtros_url.append(f"re={filtros.get('anoMax', filtros.get('ano_max'))}")
        # KM filters: OLX uses 'mi' (min) and 'me' (max) in querystring
        if filtros.get('kmMin') or filtros.get('km_min'):
            filtros_url.append(f"mi={filtros.get('kmMin', filtros.get('km_min'))}")
        if filtros.get('kmMax') or filtros.get('km_max'):
            filtros_url.append(f"me={filtros.get('kmMax', filtros.get('km_max'))}")

        # Depois de carregar a página, aplicar filtros adicionais via cliques
        # Esses filtros serão aplicados dinamicamente após a página carregar

        url = base
        if filtros_url:
            url += "?" + "&".join(filtros_url)

        logar(f"[OLX] Acessando: {url}")
        driver.get(url)
        time.sleep(2)

        # Aplicar filtros adicionais que não são passados via URL na OLX
        try:
            # Filtro de portas
            if filtros.get("portas"):
                portas_valor = filtros.get("portas", "").strip()
                if portas_valor:
                    try:
                        # Procura por fieldset com legend contendo "Portas"
                        fieldsets = driver.find_elements(By.CSS_SELECTOR, 'fieldset')
                        portas_found = False
                        for fieldset in fieldsets:
                            try:
                                legend = fieldset.find_element(By.TAG_NAME, 'legend')
                                if 'portas' in legend.text.lower() or 'doors' in legend.text.lower():
                                    checkboxes = fieldset.find_elements(By.CSS_SELECTOR, 'input[type="checkbox"]')
                                    for checkbox in checkboxes:
                                        try:
                                            parent = checkbox.find_element(By.XPATH, "ancestor::label")
                                            label_text = parent.text.lower()
                                            if portas_valor.lower() in label_text:
                                                if not checkbox.is_selected():
                                                    driver.execute_script("arguments[0].click();", checkbox)
                                                    time.sleep(0.8)
                                                logar(f"[OLX] Filtro Portas aplicado: {portas_valor}")
                                                portas_found = True
                                                break
                                        except Exception:
                                            continue
                                    if portas_found:
                                        break
                            except Exception:
                                continue
                        if not portas_found:
                            logar(f"[OLX] Aviso: Filtro de portas nao encontrado na pagina")
                    except Exception as e:
                        logar(f"[OLX] Aviso: Nao foi possivel aplicar filtro de portas: {e}")

            # Filtro de combustível
            if filtros.get("combustivel"):
                combustivel_valor = filtros.get("combustivel", "").strip().lower()
                try:
                    fieldsets = driver.find_elements(By.CSS_SELECTOR, 'fieldset')
                    for fieldset in fieldsets:
                        try:
                            legend = fieldset.find_element(By.TAG_NAME, 'legend')
                            if 'combustível' in legend.text.lower() or 'combustivel' in legend.text.lower():
                                checkboxes = fieldset.find_elements(By.CSS_SELECTOR, 'input[type="checkbox"]')
                                for checkbox in checkboxes:
                                    try:
                                        parent = checkbox.find_element(By.XPATH, "ancestor::label")
                                        label_text = parent.text.lower()
                                        if combustivel_valor in label_text:
                                            if not checkbox.is_selected():
                                                driver.execute_script("arguments[0].click();", checkbox)
                                                time.sleep(0.5)
                                            logar(f"[OLX] Filtro Combustível aplicado: {combustivel_valor}")
                                            break
                                    except Exception:
                                        continue
                                break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[OLX] Aviso: Nao foi possivel aplicar filtro de combustível: {e}")

            # Filtro de transmissão
            if filtros.get("transmissao"):
                transmissao_valor = filtros.get("transmissao", "").strip().lower()
                try:
                    fieldsets = driver.find_elements(By.CSS_SELECTOR, 'fieldset')
                    for fieldset in fieldsets:
                        try:
                            legend = fieldset.find_element(By.TAG_NAME, 'legend')
                            if 'transmissão' in legend.text.lower() or 'transmissao' in legend.text.lower():
                                checkboxes = fieldset.find_elements(By.CSS_SELECTOR, 'input[type="checkbox"]')
                                for checkbox in checkboxes:
                                    try:
                                        parent = checkbox.find_element(By.XPATH, "ancestor::label")
                                        label_text = parent.text.lower()
                                        if transmissao_valor in label_text:
                                            if not checkbox.is_selected():
                                                driver.execute_script("arguments[0].click();", checkbox)
                                                time.sleep(0.5)
                                            logar(f"[OLX] Filtro Transmissão aplicado: {transmissao_valor}")
                                            break
                                    except Exception:
                                        continue
                                break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[OLX] Aviso: Nao foi possivel aplicar filtro de transmissão: {e}")

            # Filtro de cor
            if filtros.get("cor"):
                cor_valor = filtros.get("cor", "").strip().lower()
                try:
                    fieldsets = driver.find_elements(By.CSS_SELECTOR, 'fieldset')
                    for fieldset in fieldsets:
                        try:
                            legend = fieldset.find_element(By.TAG_NAME, 'legend')
                            if 'cor' in legend.text.lower() or 'color' in legend.text.lower():
                                checkboxes = fieldset.find_elements(By.CSS_SELECTOR, 'input[type="checkbox"]')
                                for checkbox in checkboxes:
                                    try:
                                        parent = checkbox.find_element(By.XPATH, "ancestor::label")
                                        label_text = parent.text.lower()
                                        if cor_valor in label_text:
                                            if not checkbox.is_selected():
                                                driver.execute_script("arguments[0].click();", checkbox)
                                                time.sleep(0.5)
                                            logar(f"[OLX] Filtro Cor aplicado: {cor_valor}")
                                            break
                                    except Exception:
                                        continue
                                break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[OLX] Aviso: Nao foi possivel aplicar filtro de cor: {e}")

            time.sleep(1)
        except Exception as e:
            logar(f"[OLX] Aviso: Erro ao aplicar filtros dinamicos: {e}")

        pagina = 1
        while not should_stop() and pagina <= 5:  # Limitar a 5 páginas para não demorar muito
            logar(f"[OLX] Pagina {pagina}")
            try:
                # wait for any ad-like element to appear
                WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, 'section.olx-adcard, li[data-lurker-listitemid], a[data-testid="ad-card"], .sc-1fcmfeb-2')))
            except:
                logar("[OLX] Nenhum anuncio encontrado ou pagina nao carregou (fallback check). Tentando seletores alternativos.")

            # Try multiple possible selectors to find ads (fallbacks for markup changes)
            anuncios = []
            try:
                anuncios = driver.find_elements(By.CSS_SELECTOR, 'section.olx-adcard')
            except:
                anuncios = []
            if not anuncios:
                try:
                    anuncios = driver.find_elements(By.CSS_SELECTOR, 'li[data-lurker-listitemid], a[data-testid="ad-card"], .sc-1fcmfeb-2, div.sc-1fcmfeb-2')
                except:
                    anuncios = []

            # Final fallback: any anchor inside main list that looks like an ad
            if not anuncios:
                try:
                    anchors = driver.find_elements(By.CSS_SELECTOR, 'a[href^="https://www.olx.com.br/ans/"], a[href*="/anuncio/"]')
                    anuncios = anchors[:30]
                except:
                    anuncios = []

            if not anuncios:
                logar("[OLX] Nenhum anuncio detectado com seletores conhecidos. Salvando snapshot para analise.")
                try:
                    with open('olx_page_snapshot.html', 'w', encoding='utf-8') as f:
                        f.write(driver.page_source[:100000])
                except:
                    pass
                break

            for anuncio in anuncios:
                if should_stop():
                    break
                try:
                    # Attempt to extract name/value/image from ad container or anchor
                    nome = ""
                    try:
                        nome = anuncio.find_element(By.CSS_SELECTOR, 'h2').text.strip()
                    except:
                        try:
                            nome = anuncio.text.split('\n')[0].strip()
                        except:
                            nome = ''
                    imagem = ''
                    try:
                        img_el = anuncio.find_element(By.CSS_SELECTOR, 'picture img')
                        imagem = img_el.get_attribute('src')
                    except:
                        try:
                            img_el = anuncio.find_element(By.CSS_SELECTOR, 'img')
                            imagem = img_el.get_attribute('src')
                        except:
                            imagem = ''
                    valor = ''
                    price_selectors = [
                        'span[data-testid="ad-price"]',
                        'div[data-testid="ad-price"]',
                        'span[data-testid="listing-card-price"]',
                        '.olx-adcard__price',
                        '.sc-1fcmfeb-4',
                        '.ad-card__price',
                        '.price',
                    ]
                    for selector in price_selectors:
                        try:
                            price_el = anuncio.find_element(By.CSS_SELECTOR, selector)
                            text = price_el.text.strip()
                            if text:
                                valor = text
                                break
                        except Exception:
                            continue
                    if not valor:
                        try:
                            raw_text = anuncio.text
                            if raw_text:
                                for line in [line.strip() for line in raw_text.splitlines() if line.strip()]:
                                    cleaned = line.replace('\u00a0', ' ')
                                    if 'R$' in cleaned:
                                        valor = cleaned
                                        break
                        except Exception:
                            valor = ''
                    km = ''
                    motor = ''
                    portas = ''
                    combustivel = ''
                    potencia_motor = ''
                    cambio = ''
                    sistema_eletrico = ''
                    try:
                        detalhes = anuncio.find_elements(By.CSS_SELECTOR, '.olx-adcard__detail')
                        if detalhes:
                            km = detalhes[0].get_attribute('aria-label') or ''
                            # Try to extract all detail elements
                            for detalhe in detalhes:
                                aria_label = detalhe.get_attribute('aria-label') or ''
                                if 'motor' in aria_label.lower() and 'combustivel' not in aria_label.lower():
                                    motor = aria_label.replace('Motor ', '').replace('motor ', '').strip()
                                elif 'porta' in aria_label.lower() or 'door' in aria_label.lower():
                                    portas = aria_label.replace('Porta ', '').replace('porta ', '').replace('Portas ', '').replace('portas ', '').strip()
                                elif 'combustivel' in aria_label.lower() or 'combustível' in aria_label.lower():
                                    combustivel = aria_label.replace('Combustível ', '').replace('combustível ', '').replace('Combustivel ', '').replace('combustivel ', '').strip()
                                elif 'potencia' in aria_label.lower() or 'potência' in aria_label.lower():
                                    potencia_motor = aria_label.replace('Potência ', '').replace('potência ', '').replace('Potencia ', '').replace('potencia ', '').strip()
                                elif 'cambio' in aria_label.lower() or 'câmbio' in aria_label.lower() or 'transmissao' in aria_label.lower() or 'transmissão' in aria_label.lower():
                                    cambio = aria_label.replace('Câmbio ', '').replace('câmbio ', '').replace('Cambio ', '').replace('cambio ', '').replace('Transmissão ', '').replace('transmissão ', '').replace('Transmissao ', '').replace('transmissao ', '').strip()
                                elif 'eletrico' in aria_label.lower() or 'elétrico' in aria_label.lower():
                                    sistema_eletrico = aria_label.replace('Elétrico ', '').replace('elétrico ', '').replace('Eletrico ', '').replace('eletrico ', '').strip()
                    except:
                        km = ''
                    local = ''
                    try:
                        local = anuncio.find_element(By.CSS_SELECTOR, '.olx-adcard__location').text.strip()
                    except:
                        local = ''
                    link = ''
                    try:
                        link = anuncio.get_attribute('href') or anuncio.find_element(By.CSS_SELECTOR, 'a').get_attribute('href')
                    except:
                        link = ''

                    # Aplicar filtros adicionais locais (modelo, km, carroceria) usando normalização
                    modelo = normalize_text(filtros.get('modelo') or '')
                    nome_norm = normalize_text(nome)
                    if modelo and modelo not in nome_norm:
                        continue
                    carroceria = normalize_text(filtros.get('carroceria') or '')
                    if carroceria and carroceria not in nome_norm:
                        continue
                    try:
                        km_numbers = ''.join(ch for ch in km if ch.isdigit())
                        if km_numbers:
                            vkm = int(km_numbers)
                            kmin = int(filtros.get('kmMin') or filtros.get('km_min') or 0)
                            kmax = int(filtros.get('kmMax') or filtros.get('km_max') or 0) or 10**9
                            if vkm < kmin or vkm > kmax:
                                continue
                    except Exception:
                        pass

                    dado = {
                        "Nome do Carro": nome,
                        "Valor": valor,
                        "KM": km,
                        "Motor": motor,
                        "Portas": portas,
                        "Localização": local,
                        "Imagem": imagem,
                        "Link": link,
                        "Portal": "OLX"
                    }
                    if filtros.get('captureFullDetails'):
                        dado["Combustível"] = combustivel
                        dado["Potência do Motor"] = potencia_motor
                        dado["Câmbio"] = cambio
                        dado["Sistema Elétrico"] = sistema_eletrico
                    add_dado(dado)

                    logar(f"[OK] OLX - {nome}")
                except Exception:
                    continue

            # Próxima página: try rel=next or aria-label/title fallbacks
            try:
                next_link = None
                advanced = False

                # Prefer anchors with rel="next"
                try:
                    el = driver.find_element(By.CSS_SELECTOR, 'a[rel="next"]')
                    href = el.get_attribute('href')
                    if href:
                        next_link = href
                        advanced = True
                except Exception:
                    pass

                # aria-label / title fallbacks
                if not advanced:
                    try:
                        el = driver.find_element(By.CSS_SELECTOR, 'a[aria-label*="Próxima"], a[title*="Próxima"], a[aria-label*="Avançar"], a[title*="Avançar"]')
                        href = el.get_attribute('href')
                        if href:
                            next_link = href
                            advanced = True
                    except Exception:
                        pass

                # Inspect anchors by text content
                if not advanced:
                    try:
                        anchors = driver.find_elements(By.TAG_NAME, 'a')
                        for anchor in anchors:
                            label = normalize_text(anchor.text or '')
                            if not label:
                                continue
                            if 'proxima' in label or 'proxima pagina' in label or 'avancar' in label or 'next' in label:
                                href = anchor.get_attribute('href')
                                if href:
                                    next_link = href
                                    advanced = True
                                    break
                    except Exception:
                        pass

                # Button element wrapping the next-page anchor
                if not advanced:
                    try:
                        button = driver.find_element(By.XPATH, "//button[contains(@class,'olx-core-button')][descendant::a]")
                        anchor = button.find_element(By.TAG_NAME, 'a')
                        label = normalize_text(anchor.text or '')
                        if label and ('proxima' in label or 'proxima pagina' in label or 'avancar' in label or 'next' in label):
                            href = anchor.get_attribute('href')
                            if href:
                                next_link = href
                                advanced = True
                    except Exception:
                        pass

                if advanced and next_link:
                    driver.get(next_link)
                    pagina += 1
                    time.sleep(2)
                else:
                    break
            except Exception:
                break

        driver.quit()

    except Exception as e:
        logar(f"[ERRO] OLX - Erro: {str(e)}")

def scraping_webmotors(filtros):
    try:
        # Inputs
        cidade_uf_in = filtros.get("cidadeUf") or filtros.get("cidade_uf") or "mg-belo-horizonte"
        cidade_nome = (filtros.get("cidade") or "").strip()
        ano_min = filtros.get("anoMin", filtros.get("ano_min", 2014))
        preco_max = filtros.get("precoMax", filtros.get("preco_max", 20000))
        km_max = filtros.get("kmMax", filtros.get("km_max", 60000))
        marca_slug = slugify(filtros.get('marca') or '')
        modelo_slug = slugify(filtros.get('modelo') or '')
        carroceria_slug = filtros.get('carroceria') or filtros.get('carroceria')

        # Derive UF (state) and optional city path for Webmotors
        uf = (cidade_uf_in.split('-')[0] or 'mg').lower()
        city_slug = slugify(cidade_nome) if cidade_nome else ''
        # Map full state names to UF if user typed state in cidade
        STATE_NAME_TO_UF = {
            'minas-gerais': 'mg', 'sao-paulo': 'sp', 'são-paulo': 'sp', 'rio-de-janeiro': 'rj',
            'espirito-santo': 'es', 'espírito-santo': 'es', 'parana': 'pr', 'paraná': 'pr',
        }
        if city_slug in STATE_NAME_TO_UF:
            uf = STATE_NAME_TO_UF[city_slug]
            city_slug = ''
        # Build path segment: state-only (e.g., /carros/mg) or state-city (e.g., /carros/mg-contagem)
        if city_slug and city_slug != 'belo-horizonte':
            cidade_path = f"{uf}-{city_slug}"
        else:
            cidade_path = uf

        # Build path: include marca/modelo after location if provided
        path_prefix = f"https://www.webmotors.com.br/carros/{cidade_path}"
        if marca_slug and modelo_slug:
            path_prefix += f"/{marca_slug}/{modelo_slug}"
        elif marca_slug:
            path_prefix += f"/{marca_slug}"

        base = f"{path_prefix}/de.{ano_min}?"

        # Compute estadocidade: "Minas Gerais-Contagem" or just "Minas Gerais"
        UF_TO_STATE_NAME = {
            'mg': 'Minas Gerais', 'sp': 'São Paulo', 'rj': 'Rio de Janeiro', 'es': 'Espírito Santo', 'pr': 'Paraná'
        }
        state_name = UF_TO_STATE_NAME.get(uf, uf.upper())
        if '-' in cidade_path:
            city_title = city_slug.replace('-', ' ').title()
            estadocidade_val = f"{state_name}-{city_title}"
        else:
            estadocidade_val = state_name

        params = [
            "lkid=1022",
            "tipoveiculo=carros",
            f"estadocidade={quote(estadocidade_val)}",
            f"anode={ano_min}",
            f"precoate={preco_max}",
            f"kmate={km_max}",
            "page=1"
        ]
        if carroceria_slug:
            params.append(f"carroceria={carroceria_slug}")
        if filtros.get('marca'):
            params.append(f"marca1={slugify(filtros.get('marca')).upper()}")
        if filtros.get('modelo'):
            params.append(f"modelo1={slugify(filtros.get('modelo')).upper()}")

        url = base + "&".join(params)

        # Prefer ZenRows for Webmotors if API key available
        import os, re, html
        api_key = os.getenv('ZENROWS_API_KEY') or (filtros.get('zenrows_api_key') or '').strip()
        if api_key:
            logar(f"[WEBMOTORS][ZenRows] Acessando: {url}")
            def extract_text(pattern: str, s: str) -> str:
                m = re.search(pattern, s, flags=re.S|re.I)
                if not m:
                    return ''
                txt = re.sub(r"<[^>]+>", " ", m.group(1))
                return html.unescape(re.sub(r"\s+", " ", txt).strip())

            page = 1
            total_added = 0
            while not should_stop():
                paged = re.sub(r"[?&]page=\d+", "", url)
                conj = "&" if "?" in paged else "?"
                page_url = f"{paged}{conj}page={page}"
                html_text = ''
                waits = [3000, 6000, 9000, 12000]
                for w in waits:
                    zen_url = (
                        "https://api.zenrows.com/v1/?" +
                        f"url={quote(page_url, safe='')}" +
                        f"&apikey={quote(api_key)}&js_render=true&premium_proxy=true&antibot=true&wait={w}"
                    )
                    try:
                        from urllib.request import urlopen
                        with urlopen(zen_url, timeout=90) as resp:
                            html_text = resp.read().decode('utf-8', errors='ignore')
                        try:
                            fname = f"webmotors_debug_page_{page}_wait{w}.html"
                            with open(fname, 'w', encoding='utf-8') as f:
                                f.write(html_text)
                            logar(f"[WEBMOTORS][ZenRows] HTML salvo em {fname} (tamanho {len(html_text)} bytes)")
                        except Exception:
                            pass
                        # Check if cards exist; if yes, break retries
                        probe = re.search(r'(data-testid="vehicle_card_oem_container"|_Card_)', html_text, flags=re.I)
                        if probe:
                            break
                    except Exception as e:
                        logar(f"[WEBMOTORS][ZenRows] Falha ao buscar pagina {page} com wait={w}: {e}")
                        continue

                cards = re.findall(r'(data-testid="vehicle_card_oem_container"[\s\S]*?</article>)', html_text or '', flags=re.I)
                if not cards:
                    cards = re.findall(r'(data-testid="vehicle_card_[^"]+"[\s\S]*?</article>)', html_text or '', flags=re.I)
                if not cards:
                    cards = re.findall(r'(<div[^>]+class="[^"]*_Card_[^"]*"[\s\S]*?</div>\s*</div>)', html_text or '', flags=re.I)
                if not cards:
                    cards = re.findall(r'(<article[\s\S]*?R\$[\s\S]*?</article>)', html_text or '', flags=re.I)
                if not cards:
                    # Fallback: derive cards from product links windows
                    links_abs = re.findall(r'href="(https?://www\.webmotors\.com\.br/comprar/[^"]+)"', html_text or '', flags=re.I)
                    links_rel = re.findall(r'href="(/comprar/[^"]+)"', html_text or '', flags=re.I)
                    links = []
                    seen = set()
                    for l in links_abs + links_rel:
                        full = l if l.startswith('http') else ('https://www.webmotors.com.br' + l)
                        if full not in seen:
                            seen.add(full)
                            links.append(full)
                    if links:
                        for full in links:
                            try:
                                idx = (html_text or '').find(full)
                                if idx == -1:
                                    continue
                                start = max(0, idx - 2500)
                                end = min(len(html_text or ''), idx + 2500)
                                ctx = (html_text or '')[start:end]

                                def ctx_extract(pattern: str) -> str:
                                    m = re.search(pattern, ctx, flags=re.S|re.I)
                                    if not m:
                                        return ''
                                    t = re.sub(r"<[^>]+>", " ", m.group(1))
                                    return html.unescape(re.sub(r"\s+", " ", t).strip())

                                nome = ctx_extract(r'<h2[^>]*>([\s\S]*?)</h2>')
                                preco = ctx_extract(r'data-testid="vehicle_card_oem_price"[^>]*>([\s\S]*?)</')
                                if not preco:
                                    preco = ctx_extract(r'<p[^>]*class="[^"]*_body-bold-large[^"]*"[^>]*>([\s\S]*?)</p>')
                                if not preco:
                                    preco = ctx_extract(r'<p[^>]*class="[^"]*_web-subtitle-medium[^"]*"[^>]*>([\s\S]*?)</p>')
                                if not preco:
                                    preco = ctx_extract(r'<p[^>]*class="[^"]*Price[^"]*"[^>]*>([\s\S]*?)</p>')
                                if not preco:
                                    preco = ctx_extract(r'<p[^>]*>(R\$[\s\S]*?)</p>')
                                km = ctx_extract(r'(?:\b|>)([\d\.]+\s*km)(?:\b|<)')
                                local = ''
                                alt_loc = re.search(r'<p[^>]*>([^<]*(?:MG|Minas|BH|Contagem|Betim|RJ|SP|PR)[^<]*)</p>', ctx, flags=re.I)
                                if alt_loc:
                                    local = alt_loc.group(1)
                                img_m = re.search(r'<img[^>]+src="([^"]+)"', ctx, flags=re.I)
                                imagem = img_m.group(1) if img_m else ''

                                add_dado({
                                    "Nome do Carro": nome,
                                    "Valor": preco,
                                    "KM": km,
                                    "Localização": local,
                                    "Imagem": imagem,
                                    "Link": full,
                                    "Portal": "Webmotors"
                                })
                                total_added += 1
                            except Exception:
                                continue
                    if not cards and page == 1 and total_added == 0:
                        logar("[WEBMOTORS] Nenhum carro encontrado apos esperas.")
                    if not cards:
                        break

                for block in cards:
                    try:
                        nome = extract_text(r'data-testid="vehicle_card_oem_title"[^>]*>([\s\S]*?)</', block)
                        if not nome:
                            nome = extract_text(r'<h2[^>]*>([\s\S]*?)</h2>', block)
                        preco = extract_text(r'data-testid="vehicle_card_oem_price"[^>]*>([\s\S]*?)</', block)
                        if not preco:
                            preco = extract_text(r'<p[^>]*class="[^"]*_body-bold-large[^"]*"[^>]*>([\s\S]*?)</p>', block)
                        if not preco:
                            preco = extract_text(r'<p[^>]*class="[^"]*_web-subtitle-medium[^"]*"[^>]*>([\s\S]*?)</p>', block)
                        if not preco:
                            preco = extract_text(r'<p[^>]*class="[^"]*Price[^"]*"[^>]*>([\s\S]*?)</p>', block)
                        if not preco:
                            preco = extract_text(r'<p[^>]*>(R\$[\s\S]*?)</p>', block)
                        km = extract_text(r'data-testid="vehicle_card_oem_odometer"[^>]*>([\s\S]*?)</', block)
                        local = extract_text(r'data-testid="vehicle_card_oem_year"[^>]*>[\s\S]*?</[^>]+>[\s\S]*?(?:<p[^>]*>([\s\S]*?)</p>)', block)
                        img_m = re.search(r'<img[^>]+src="([^"]+)"', block, flags=re.I)
                        imagem = img_m.group(1) if img_m else ''
                        link_m = re.search(r'<a[^>]+href="([^"]+)"', block, flags=re.I)
                        link = link_m.group(1) if link_m else ''
                        if link and link.startswith('/'):
                            link = 'https://www.webmotors.com.br' + link

                        # Fallbacks if fields missing
                        if not preco:
                            alt_price = re.search(r'(R\$\s*[\d\.,]+)', block, flags=re.I)
                            if alt_price:
                                preco = alt_price.group(1)
                        if not km:
                            alt_km = re.search(r'(?:\b|>)([\d\.]+\s*km)(?:\b|<)', block, flags=re.I)
                            if alt_km:
                                km = alt_km.group(1)
                        if not local:
                            alt_loc = re.search(r'<p[^>]*>([^<]*(?:MG|Minas|BH|Contagem|Betim|RJ|SP|PR)[^<]*)</p>', block, flags=re.I)
                            if alt_loc:
                                local = alt_loc.group(1)

                        add_dado({
                            "Nome do Carro": nome,
                            "Valor": preco,
                            "KM": km,
                            "Localização": local,
                            "Imagem": imagem,
                            "Link": link,
                            "Portal": "Webmotors"
                        })
                        total_added += 1
                    except Exception:
                        continue

                page += 1
                if page > 50:
                    break
            return

        if not api_key:
            logar("[WEBMOTORS] ZENROWS_API_KEY não definido. Usando Selenium.")

        # Fallback: Selenium scraping
        options = Options()
        options.headless = True
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        driver = webdriver.Firefox(service=Service(), options=options)
        logar(f"[WEBMOTORS][Selenium] Acessando: {url}")
        driver.get(url)
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_container"], div[class*="_Card_"]'))
            )
        except Exception:
            pass

        pagina = 1
        while not should_stop():
            carros = driver.find_elements(By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_container"], div[class*="_Card_"]')
            if not carros and pagina == 1:
                try:
                    WebDriverWait(driver, 8).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_container"], div[class*="_Card_"]'))
                    )
                    carros = driver.find_elements(By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_container"], div[class*="_Card_"]')
                except Exception:
                    pass
            if not carros and pagina == 1:
                logar("[WEBMOTORS] Nenhum carro encontrado.")
            for carro in carros:
                if should_stop():
                    break
                try:
                    nome = carro.find_element(By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_title"]').text
                    preco = carro.find_element(By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_price"]').text
                    km = carro.find_element(By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_odometer"]').text
                    local_elem = carro.find_elements(By.CSS_SELECTOR, '[data-testid="vehicle_card_oem_year"]')
                    local = local_elem[0].find_element(By.XPATH, "../../..").text.split("\n")[-1] if local_elem else ""
                    imagem_elem = carro.find_elements(By.TAG_NAME, "img")
                    imagem = imagem_elem[0].get_attribute("src") if imagem_elem else ""
                    link = carro.find_element(By.TAG_NAME, "a").get_attribute("href")

                    add_dado({
                        "Nome do Carro": nome,
                        "Valor": preco,
                        "KM": km,
                        "Localização": local,
                        "Imagem": imagem,
                        "Link": link,
                        "Portal": "Webmotors"
                    })
                except Exception:
                    continue

            try:
                next_btn = driver.find_element(By.CSS_SELECTOR, 'button[data-testid="next-page"]')
                if not next_btn.is_enabled():
                    break
                driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
                time.sleep(0.8)
                next_btn.click()
                pagina += 1
                time.sleep(2)
            except Exception:
                break

        driver.quit()

    except Exception as e:
        logar(f"[ERRO] Webmotors - Erro: {str(e)}")

def scraping_mercado_livre(filtros):
    try:
        options = Options()
        options.headless = True
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        driver = webdriver.Firefox(service=Service(), options=options)

        # Build location slug: prefer cidadeMl, fallback to cidade
        localizacao_raw = filtros.get("cidadeMl") or filtros.get("cidade") or filtros.get("cidade_ml") or "belo-horizonte-minas-gerais"
        localizacao = slugify(localizacao_raw)

        def parse_int_filter(value, default=0):
            try:
                if value is None:
                    return default
                text = str(value).strip()
                if not text:
                    return default
                cleaned = re.sub(r"[^0-9]", "", text)
                return int(cleaned) if cleaned else default
            except Exception:
                return default

        ano_min = parse_int_filter(filtros.get("anoMin") or filtros.get("ano_min"), 0)
        preco_min = parse_int_filter(filtros.get("precoMin") or filtros.get("preco_min"), 0)
        preco_max = parse_int_filter(filtros.get("precoMax") or filtros.get("preco_max"), 0)
        km_min = parse_int_filter(filtros.get("kmMin") or filtros.get("km_min"), 0)
        km_max = parse_int_filter(filtros.get("kmMax") or filtros.get("km_max"), 0)

        base_url = "https://lista.mercadolivre.com.br/veiculos/"

        marca_slug = slugify(filtros.get('marca') or '')
        modelo_slug = slugify(filtros.get('modelo') or '')

        if marca_slug and modelo_slug:
            # /carros-caminhonetes/{marca}/{modelo}-em-{localizacao}/
            base_url += f"carros-caminhonetes/{marca_slug}/{modelo_slug}-em-{localizacao}/"
        elif modelo_slug and not marca_slug:
            # /{modelo}-em-{localizacao}/ (e.g. /civic-em-belo-horizonte/)
            base_url += f"{modelo_slug}-em-{localizacao}/"
        elif marca_slug:
            base_url += f"carros-caminhonetes/{marca_slug}-em-{localizacao}/"
        elif localizacao:
            base_url += f"carros-caminhonetes-em-{localizacao}/"
        else:
            base_url += "carros-caminhonetes/"

        filtros_path: list[str] = []
        has_price = bool(preco_min or preco_max)
        has_km = bool(km_min or km_max)
        has_year = bool(ano_min)

        if has_price:
            price_min_val = preco_min if preco_min else 0
            price_max_val = preco_max if preco_max else price_min_val or 0
            if price_max_val and price_min_val and price_min_val > price_max_val:
                price_min_val, price_max_val = price_max_val, price_min_val
            filtros_path.append(f"_PriceRange_{price_min_val}-{price_max_val}")
        if has_km:
            km_min_val = km_min if km_min else 0
            km_max_val = km_max if km_max else 999999
            if km_max_val and km_min_val and km_min_val > km_max_val:
                km_min_val, km_max_val = km_max_val, km_min_val
            filtros_path.append(f"_KILOMETERS_{km_min_val}km-{km_max_val}km")
        if has_year:
            filtros_path.append(f"_YearRange_{ano_min}-0")

        carroceria_raw = filtros.get('carroceria') or ''
        carroceria_code = None
        if carroceria_raw:
            carroceria_code = BODY_TYPE_CODES.get(normalize_text(carroceria_raw))
            if carroceria_code:
                filtros_path.append(f"_VEHICLE*BODY*TYPE_{carroceria_code}")

        # Mercado Livre requer NoIndex quando usamos filtros na URL para evitar novas paginas de categoria
        if filtros_path and "_NoIndex_True" not in filtros_path:
            filtros_path.append("_NoIndex_True")

        url = base_url + ''.join(filtros_path) + "?new_categories_landing=false"

        anchor_params = []
        # KM anchor
        if has_km:
            km_min_val = km_min if km_min else 0
            km_max_val = km_max if km_max else 999999
            km_label = f"{format_int_br(km_min_val)} a {format_int_br(km_max_val)} km".replace(' ', '+')
            anchor_params.extend([
                "applied_filter_id=KILOMETERS",
                "applied_filter_name=Quilômetros",
                "applied_filter_order=7",
                f"applied_value_id=[{km_min_val}km-{km_max_val}km]",
                f"applied_value_name={km_label}",
                "applied_value_order=0",
                "applied_value_results=0",
                "is_custom=false",
            ])
        # Carroceria anchor
        if carroceria_code and carroceria_raw:
            carroceria_label_display = carroceria_raw.strip().replace(' ', '+') if carroceria_raw else ''
            anchor_params.extend([
                "applied_filter_id=VEHICLE_BODY_TYPE",
                "applied_filter_name=Tipo+de+carroceria",
                "applied_filter_order=14",
                f"applied_value_id={carroceria_code}",
                f"applied_value_name={carroceria_label_display}",
                "applied_value_order=0",
                "applied_value_results=0",
                "is_custom=false",
            ])
        # Preco anchor (mesmo sem carroceria)
        if has_price:
            if preco_min and preco_max:
                price_id = f"{price_min_val}-{price_max_val}"
                price_name = f"{format_int_br(price_min_val)} a {format_int_br(price_max_val)}"
            elif preco_max:
                price_id = f"*-{price_max_val}"
                price_name = f"ate {format_int_br(price_max_val)}"
            else:
                price_id = f"{price_min_val}-*"
                price_name = f"a partir de {format_int_br(price_min_val)}"
            price_name_enc = price_name.replace(' ', '+')
            anchor_params.extend([
                "applied_filter_id=price",
                "applied_filter_name=Preco",
                "applied_filter_order=10",
                f"applied_value_id={price_id}",
                f"applied_value_name={price_name_enc}",
                "applied_value_order=4",
                "applied_value_results=UNKNOWN_RESULTS",
                "is_custom=true",
            ])

        anchor = ""
        if anchor_params:
            anchor = "#" + quote("&".join(anchor_params), safe='+')

        final_url = url + anchor

        logar(f"[MERCADO_LIVRE] Acessando: {final_url}")
        driver.get(final_url)
        time.sleep(2)

        carroceria_aplicada_via_url = bool(carroceria_code)

        # Aplicar filtros adicionais clicando nos links de filtro
        try:
            # Filtro de portas
            if filtros.get("portas"):
                portas_valor = filtros.get("portas", "").lower().strip()
                try:
                    filter_sections = driver.find_elements(By.CSS_SELECTOR, 'div.ui-search-filter-dl')
                    for section in filter_sections:
                        try:
                            title = section.find_element(By.CSS_SELECTOR, 'h3.ui-search-filter-dt-title')
                            if 'porta' in title.text.lower() or 'doors' in title.text.lower():
                                # Procurar pelos links de filtro
                                links = section.find_elements(By.CSS_SELECTOR, 'a.ui-search-link')
                                for link in links:
                                    try:
                                        filter_name = link.find_element(By.CSS_SELECTOR, '.ui-search-filter-name')
                                        if portas_valor in filter_name.text.lower():
                                            driver.execute_script("arguments[0].click();", link)
                                            time.sleep(1)
                                            logar(f"[MERCADO_LIVRE] Filtro Portas aplicado: {portas_valor}")
                                            raise StopIteration
                                    except Exception:
                                        continue
                        except StopIteration:
                            break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[MERCADO_LIVRE] Aviso: Nao foi possivel aplicar filtro de portas: {e}")

            # Filtro de transmissão
            if filtros.get("transmissao"):
                trans_valor = filtros.get("transmissao", "").lower().strip()
                try:
                    filter_sections = driver.find_elements(By.CSS_SELECTOR, 'div.ui-search-filter-dl')
                    for section in filter_sections:
                        try:
                            title = section.find_element(By.CSS_SELECTOR, 'h3.ui-search-filter-dt-title')
                            if 'transmissão' in title.text.lower() or 'transmissao' in title.text.lower():
                                links = section.find_elements(By.CSS_SELECTOR, 'a.ui-search-link')
                                for link in links:
                                    try:
                                        filter_name = link.find_element(By.CSS_SELECTOR, '.ui-search-filter-name')
                                        if trans_valor in filter_name.text.lower():
                                            driver.execute_script("arguments[0].click();", link)
                                            time.sleep(1)
                                            logar(f"[MERCADO_LIVRE] Filtro Transmissão aplicado: {trans_valor}")
                                            raise StopIteration
                                    except Exception:
                                        continue
                        except StopIteration:
                            break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[MERCADO_LIVRE] Aviso: Nao foi possivel aplicar filtro de transmissão: {e}")

            # Filtro de combustível
            if filtros.get("combustivel"):
                fuel_valor = filtros.get("combustivel", "").lower().strip()
                try:
                    filter_sections = driver.find_elements(By.CSS_SELECTOR, 'div.ui-search-filter-dl')
                    for section in filter_sections:
                        try:
                            title = section.find_element(By.CSS_SELECTOR, 'h3.ui-search-filter-dt-title')
                            if 'combustível' in title.text.lower() or 'combustivel' in title.text.lower():
                                links = section.find_elements(By.CSS_SELECTOR, 'a.ui-search-link')
                                for link in links:
                                    try:
                                        filter_name = link.find_element(By.CSS_SELECTOR, '.ui-search-filter-name')
                                        if fuel_valor in filter_name.text.lower():
                                            driver.execute_script("arguments[0].click();", link)
                                            time.sleep(1)
                                            logar(f"[MERCADO_LIVRE] Filtro Combustível aplicado: {fuel_valor}")
                                            raise StopIteration
                                    except Exception:
                                        continue
                        except StopIteration:
                            break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[MERCADO_LIVRE] Aviso: Nao foi possivel aplicar filtro de combustível: {e}")

            # Filtro de cor
            if filtros.get("cor"):
                cor_valor = filtros.get("cor", "").lower().strip()
                try:
                    filter_sections = driver.find_elements(By.CSS_SELECTOR, 'div.ui-search-filter-dl')
                    for section in filter_sections:
                        try:
                            title = section.find_element(By.CSS_SELECTOR, 'h3.ui-search-filter-dt-title')
                            if 'cor' in title.text.lower() or 'color' in title.text.lower():
                                links = section.find_elements(By.CSS_SELECTOR, 'a.ui-search-link')
                                for link in links:
                                    try:
                                        filter_name = link.find_element(By.CSS_SELECTOR, '.ui-search-filter-name')
                                        if cor_valor in filter_name.text.lower():
                                            driver.execute_script("arguments[0].click();", link)
                                            time.sleep(1)
                                            logar(f"[MERCADO_LIVRE] Filtro Cor aplicado: {cor_valor}")
                                            raise StopIteration
                                    except Exception:
                                        continue
                        except StopIteration:
                            break
                        except Exception:
                            continue
                except Exception as e:
                    logar(f"[MERCADO_LIVRE] Aviso: Nao foi possivel aplicar filtro de cor: {e}")

            time.sleep(1)
        except StopIteration:
            pass
        except Exception as e:
            logar(f"[MERCADO_LIVRE] Aviso: Erro ao aplicar filtros dinamicos: {e}")

        # If a carroceria filter was provided but not mapped, try to click it in the sidebar filters
        if carroceria_raw and not carroceria_aplicada_via_url:
            try:
                desired = normalize_text(carroceria_raw)
                sections = driver.find_elements(By.CSS_SELECTOR, 'div.ui-search-filter-dl')
                for sec in sections:
                    try:
                        h3 = sec.find_element(By.CSS_SELECTOR, 'h3.ui-search-filter-dt-title')
                        if 'carroceria' in normalize_text(h3.text) or 'tipo de carroceria' in normalize_text(h3.text):
                            links = sec.find_elements(By.CSS_SELECTOR, 'a.ui-search-link')
                            for a in links:
                                try:
                                    name_el = a.find_element(By.CSS_SELECTOR, '.ui-search-filter-name')
                                    name = normalize_text(name_el.text)
                                    if desired in name:
                                        href = a.get_attribute('href')
                                        if href:
                                            logar(f"[MERCADO_LIVRE] Aplicando filtro carroceria clicando: {name}")
                                            driver.get(href)
                                            time.sleep(2)
                                            raise StopIteration
                                except Exception:
                                    continue
                    except Exception:
                        continue
            except StopIteration:
                pass
            except Exception as e:
                logar(f"[MERCADO_LIVRE] Falha ao aplicar filtro carroceria: {e}")

        pagina = 1
        while not should_stop():
            cards = driver.find_elements(By.CSS_SELECTOR, ".ui-search-result__wrapper, .ui-search-result, .ui-search-item")
            for card in cards:
                if should_stop():
                    break
                try:
                    # Nome
                    nome = ""
                    els = card.find_elements(By.CLASS_NAME, "poly-component__title")
                    if not els:
                        els = card.find_elements(By.CSS_SELECTOR, ".ui-search-item__title, .ui-search-item__title-label")
                    if els:
                        nome = els[0].text.strip()

                    # Imagem
                    imagem = ""
                    img_el = None
                    img_candidates = card.find_elements(By.CLASS_NAME, "poly-component__picture")
                    if not img_candidates or not img_candidates[0].get_attribute('src'):
                        img_candidates = card.find_elements(By.CSS_SELECTOR, ".ui-search-result__image img, img")
                    if img_candidates:
                        img_el = img_candidates[0]
                        imagem = img_el.get_attribute('src') or img_el.get_attribute('data-src') or ""

                    # Preco
                    valor = ""
                    p = card.find_elements(By.CLASS_NAME, "andes-money-amount__fraction")
                    if not p:
                        p = card.find_elements(By.CLASS_NAME, "price-tag-fraction")
                    if p:
                        valor = p[0].text

                    # Localizacao
                    local = ""
                    l = card.find_elements(By.CLASS_NAME, "poly-component__location")
                    if l:
                        local = l[0].text.strip()

                    # KM
                    km = "N/A"
                    try:
                        km_el = card.find_element(By.XPATH, ".//li[contains(text(),'Km')]")
                        km = km_el.text
                    except Exception:
                        pass

                    # Link
                    link = ""
                    a = card.find_elements(By.TAG_NAME, "a")
                    if a:
                        link = a[0].get_attribute("href") or ""

                    if nome:
                        add_dado({
                            "Nome do Carro": nome,
                            "Valor": f"R$ {valor}" if valor else "Pre��o não informado",
                            "KM": km,
                            "Localização": local or localizacao.replace('-', ' ').title(),
                            "Imagem": imagem,
                            "Link": link,
                            "Portal": "Mercado Livre"
                        })
                except Exception:
                    continue

            try:
                btn = driver.find_element(By.CSS_SELECTOR, "li.andes-pagination__button--next a")
                href = btn.get_attribute("href")
                if not href:
                    break
                driver.get(href)
                pagina += 1
                time.sleep(1.2)
            except Exception:
                break

        driver.quit()

    except Exception as e:
        logar(f"[ERRO] Mercado Livre - Erro: {str(e)}")

def scraping_seminovos(filtros):
    try:
        options = Options()
        options.headless = True
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        driver = webdriver.Firefox(service=Service(), options=options)

        # Build seminovos URL using provided filters
        marca_slug = slugify(filtros.get('marca') or '')
        modelo_slug = slugify(filtros.get('modelo') or '')

        def _num(key_variants):
            for k in key_variants:
                v = filtros.get(k)
                if v is not None and v != "":
                    try:
                        return int(v)
                    except Exception:
                        try:
                            return int(str(v).replace('.', '').replace(',', ''))
                        except Exception:
                            return None
            return None

        ano_min = _num(['anoMin', 'ano_min', 'anoMin'])
        ano_max = _num(['anoMax', 'ano_max', 'anoMax'])
        preco_min = _num(['precoMin', 'preco_min', 'precoMin'])
        preco_max = _num(['precoMax', 'preco_max', 'precoMax'])
        km_min = _num(['kmMin', 'km_min', 'kmMin'])
        km_max = _num(['kmMax', 'km_max', 'kmMax'])

        # cidade can be an id (numeric) or a slug/name
        cidade_raw = filtros.get('cidade') or filtros.get('cidade_id') or filtros.get('cidadeId') or ''
        cidade_segment = ''
        if cidade_raw:
            # prefer explicit numeric city id when provided
            if str(cidade_raw).isdigit():
                cidade_segment = f"cidade[]-{int(cidade_raw)}"
            else:
                # Some sites expect numeric city ids (e.g., Belo Horizonte => 2700).
                # Provide a small, maintainable mapping for common cities; fallback to slug.
                city_name_to_id = {
                    slugify('belo horizonte'): 2700,
                    'bh': 2700,
                    'contagem': 2922,
                    'ibirite': 3148,
                    'betim': 2707,
                    'nova-lima': 3422,
                    'sabará': 3666,
                    'sabara': 3666,
                    'santa-luzia': 3691,
                    'joao-monlevade': 3246,
                    'joão-monlevade': 3246,
                    'joao monlevade': 3246
                }
                slug = slugify(cidade_raw)
                if slug in city_name_to_id:
                    cidade_segment = f"cidade[]-{city_name_to_id[slug]}"
                else:
                    cidade_segment = f"cidade-{slug}"

        path_parts = []
        # Always use singular 'carro' as base path
        path_parts.append('carro')
        if marca_slug:
            path_parts.append(marca_slug)
        if modelo_slug:
            path_parts.append(modelo_slug)

        if cidade_segment:
            path_parts.append(cidade_segment)

        if ano_min is not None or ano_max is not None:
            amin = '' if ano_min is None else str(ano_min)
            amax = '' if ano_max is None else str(ano_max)
            path_parts.append(f"ano-{amin}-{amax}")

        if preco_min is not None or preco_max is not None:
            pmin = '' if preco_min is None else str(preco_min)
            pmax = '' if preco_max is None else str(preco_max)
            path_parts.append(f"preco-{pmin}-{pmax}")

        if km_min is not None or km_max is not None:
            kmin = '' if km_min is None else str(km_min)
            kmax = '' if km_max is None else str(km_max)
            path_parts.append(f"km-{kmin}-{kmax}")

        base_url = "https://seminovos.com.br"
        url_path = "/".join([p for p in path_parts if p])
        url = f"{base_url}/{url_path}" if url_path else f"{base_url}/carros"

        logar(f"[SEMINOVOS] Acessando: {url}")
        driver.get(url)
        time.sleep(2)

        # Aplicar filtros adicionais via dropdowns/selects
        try:
            # Filtro de portas
            if filtros.get("portas"):
                portas_valor = filtros.get("portas", "")
                try:
                    selects = driver.find_elements(By.CSS_SELECTOR, 'select[name="portas"], select[name*="door"], select[name*="porta"]')
                    for select_el in selects:
                        options = select_el.find_elements(By.TAG_NAME, "option")
                        for option in options:
                            if portas_valor in option.text:
                                option.click()
                                time.sleep(0.5)
                                logar(f"[SEMINOVOS] Filtro Portas aplicado: {portas_valor}")
                                break
                except Exception as e:
                    logar(f"[SEMINOVOS] Aviso: Nao foi possivel aplicar filtro de portas: {e}")

            # Filtro de combustível
            if filtros.get("combustivel"):
                combustivel_valor = filtros.get("combustivel", "")
                try:
                    selects = driver.find_elements(By.CSS_SELECTOR, 'select[name*="fuel"], select[name*="combust"], select[name*="carburante"]')
                    for select_el in selects:
                        options = select_el.find_elements(By.TAG_NAME, "option")
                        for option in options:
                            if combustivel_valor.lower() in option.text.lower():
                                option.click()
                                time.sleep(0.5)
                                logar(f"[SEMINOVOS] Filtro Combustível aplicado: {combustivel_valor}")
                                break
                except Exception as e:
                    logar(f"[SEMINOVOS] Aviso: Nao foi possivel aplicar filtro de combustível: {e}")

            # Filtro de transmissão
            if filtros.get("transmissao"):
                transmissao_valor = filtros.get("transmissao", "")
                try:
                    selects = driver.find_elements(By.CSS_SELECTOR, 'select[name*="trans"], select[name*="cambio"]')
                    for select_el in selects:
                        options = select_el.find_elements(By.TAG_NAME, "option")
                        for option in options:
                            if transmissao_valor.lower() in option.text.lower():
                                option.click()
                                time.sleep(0.5)
                                logar(f"[SEMINOVOS] Filtro Transmissão aplicado: {transmissao_valor}")
                                break
                except Exception as e:
                    logar(f"[SEMINOVOS] Aviso: Nao foi possivel aplicar filtro de transmissão: {e}")

            # Filtro de cor
            if filtros.get("cor"):
                cor_valor = filtros.get("cor", "")
                try:
                    selects = driver.find_elements(By.CSS_SELECTOR, 'select[name*="cor"], select[name*="color"]')
                    for select_el in selects:
                        options = select_el.find_elements(By.TAG_NAME, "option")
                        for option in options:
                            if cor_valor.lower() in option.text.lower():
                                option.click()
                                time.sleep(0.5)
                                logar(f"[SEMINOVOS] Filtro Cor aplicado: {cor_valor}")
                                break
                except Exception as e:
                    logar(f"[SEMINOVOS] Aviso: Nao foi possivel aplicar filtro de cor: {e}")

            # Filtro de tipo de veículo
            if filtros.get("tipo_veiculo"):
                tipo_valor = filtros.get("tipo_veiculo", "")
                try:
                    selects = driver.find_elements(By.CSS_SELECTOR, 'select[name*="tipo"], select[name*="vehicle"], select[name*="tipo_veiculo"]')
                    for select_el in selects:
                        options = select_el.find_elements(By.TAG_NAME, "option")
                        for option in options:
                            if tipo_valor.lower() in option.text.lower():
                                option.click()
                                time.sleep(0.5)
                                logar(f"[SEMINOVOS] Filtro Tipo de Veículo aplicado: {tipo_valor}")
                                break
                except Exception as e:
                    logar(f"[SEMINOVOS] Aviso: Nao foi possivel aplicar filtro de tipo: {e}")

            time.sleep(1)
        except Exception as e:
            logar(f"[SEMINOVOS] Aviso: Erro ao aplicar filtros dinamicos: {e}")

        # Carregar todos os anuncios: rolar ate o fim e clicar "CARREGAR MAIS ANUNCIOS" quando presente
        def _has_load_more():
            try:
                candidates = driver.find_elements(By.CSS_SELECTOR, 'button, a, div')
                for el in candidates:
                    try:
                        txt = normalize_text(el.text or '')
                        if not txt:
                            continue
                        if ('carregar mais' in txt) and ('anuncio' in txt or 'anuncios' in txt or 'anuncios' in txt):
                            if el.is_displayed() and el.is_enabled():
                                return el
                    except Exception:
                        continue
            except Exception:
                return None
            return None

        max_cycles = 60
        no_new_clicks = 0
        last_total = 0
        while not should_stop() and max_cycles > 0:
            max_cycles -= 1

            # quantidade atual de anuncios
            try:
                before_count = len(driver.find_elements(By.CLASS_NAME, "anuncio-container"))
            except Exception:
                before_count = 0

            btn = _has_load_more()
            if btn:
                try:
                    driver.execute_script("arguments[0].scrollIntoView(true);", btn)
                    time.sleep(0.4)
                    try:
                        btn.click()
                    except Exception:
                        driver.execute_script("arguments[0].click();", btn)
                    time.sleep(1.5)
                except Exception:
                    pass

                # scroll extra para disparar carregamento
                for _ in range(3):
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(0.6)

                try:
                    after_count = len(driver.find_elements(By.CLASS_NAME, "anuncio-container"))
                except Exception:
                    after_count = before_count

                if after_count <= before_count:
                    no_new_clicks += 1
                else:
                    no_new_clicks = 0

                if no_new_clicks >= 3:
                    logar("[SEMINOVOS] Nenhum novo anuncio apos 3 cliques em 'Carregar mais anuncios'. Encerrando.")
                    break

                continue

            # Sem botao: tentativa final de rolagem; se nao aumentar total, encerrar
            for _ in range(3):
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(0.6)
            try:
                total_now = len(driver.find_elements(By.CLASS_NAME, "anuncio-container"))
            except Exception:
                total_now = last_total
            if total_now == last_total:
                break
            last_total = total_now

        anuncios = driver.find_elements(By.CLASS_NAME, "anuncio-container")
        if not anuncios:
            logar("[SEMINOVOS] Nenhum anuncio encontrado.")
        dados = []
        for anuncio in anuncios:
            if should_stop():
                break
            try:
                script = anuncio.find_element(By.TAG_NAME, "script").get_attribute("innerHTML")
                json_data = json.loads(script)

                nome = json_data.get("name", "")
                imagem = json_data.get("image", "")
                preco = json_data.get("offers", {}).get("price", "")
                km = json_data.get("mileageFromOdometer", {}).get("value", "")
                link = json_data.get("url", "")

                try:
                    localizacao_el = anuncio.find_element(By.CLASS_NAME, "localizacao")
                    local = localizacao_el.text.strip()
                except Exception:
                    local = (cidade_raw.replace('-', ' ').title() if cidade_raw else "")

                # filtros locais (opcional): validate by ano/preco/km if provided
                if ano_min is not None:
                    try:
                        import re
                        m = re.search(r"\b(19|20)\d{2}\b", nome)
                        if m and int(m.group(0)) < int(ano_min):
                            continue
                    except Exception:
                        pass
                if ano_max is not None:
                    try:
                        import re
                        m = re.search(r"\b(19|20)\d{2}\b", nome)
                        if m and int(m.group(0)) > int(ano_max):
                            continue
                    except Exception:
                        pass
                if preco_max is not None:
                    try:
                        if preco and int(str(preco).replace(".", "").replace(",", "")) > int(preco_max):
                            continue
                    except Exception:
                        pass
                if preco_min is not None:
                    try:
                        if preco and int(str(preco).replace(".", "").replace(",", "")) < int(preco_min):
                            continue
                    except Exception:
                        pass
                if km_max is not None or km_min is not None:
                    try:
                        if km:
                            vkm = int(''.join(ch for ch in str(km) if ch.isdigit()))
                            if km_min is not None and vkm < km_min:
                                continue
                            if km_max is not None and vkm > km_max:
                                continue
                    except Exception:
                        pass

                add_dado({
                    "Nome do Carro": nome,
                    "Valor": f"R$ {preco}" if str(preco) else "Preço não informado",
                    "KM": f"{km} km" if str(km) else "N/A",
                    "Localização": local,
                    "Imagem": imagem,
                    "Link": link,
                    "Portal": "Seminovos"
                })
            except Exception:
                continue

        driver.quit()

    except Exception as e:
        logar(f"[ERRO] Seminovos - Erro: {str(e)}")

def scraping_localiza(filtros):
    try:
        options = Options()
        options.headless = True
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        driver = webdriver.Firefox(service=Service(), options=options)

        # Cidade padrao: mg-belo-horizonte
        cidade_uf = filtros.get("cidadeUf", filtros.get("cidade_uf", "mg-belo-horizonte")).lower()
        page = 1
        encontrados_total = 0

        while not should_stop():
            extra = []
            ano_min = filtros.get("anoMin", filtros.get("ano_min", None))
            ano_max = filtros.get("anoMax", filtros.get("ano_max", None))
            preco_min = filtros.get("precoMin", filtros.get("preco_min", None))
            preco_max = filtros.get("precoMax", filtros.get("preco_max", None))
            marca_slug = slugify(filtros.get('marca') or '')
            modelo_slug = slugify(filtros.get('modelo') or '')
            carroceria_slug = slugify(filtros.get('carroceria') or '')
            km_max = filtros.get('kmMax') or filtros.get('km_max') or None
            if ano_min: extra.append(f"anoDe={ano_min}")
            if ano_max: extra.append(f"anoAte={ano_max}")
            if preco_min: extra.append(f"PrecoDe={preco_min}")
            if preco_max: extra.append(f"PrecoAte={preco_max}")
            if carroceria_slug: extra.append(f"categorias={carroceria_slug}")
            if km_max: extra.append(f"kmAte={km_max}")
            q = ("&"+"&".join(extra)) if extra else ""

            path_suffix = ''
            if marca_slug and modelo_slug:
                path_suffix = f"/{marca_slug}/{modelo_slug}"
            elif marca_slug:
                path_suffix = f"/{marca_slug}"

            url = f"https://seminovos.localiza.com/carros/{cidade_uf}{path_suffix}?page={page}{q}"
            logar(f"[LOCALIZA] Acessando: {url}")
            driver.get(url)
            time.sleep(3)

            cards = driver.find_elements(By.CSS_SELECTOR, '[data-testid="product-card-standard"], .mui-1fobd63, .product-card')
            if not cards:
                logar("[LOCALIZA] Nenhum card encontrado. Encerrando.")
                break

            for card in cards:
                if should_stop():
                    break
                try:
                    # Nome
                    nome = ""
                    nome_el = None
                    for sel in ["h2", "[data-testid='product-card-title']", ".name-vehicle", ".title"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            nome_el = els[0]
                            break
                    if nome_el:
                        nome = nome_el.text.replace("\n", " ").strip()

                    # Imagem
                    imagem = ""
                    img_el = None
                    for sel in ["img", "picture img"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            img_el = els[0]
                            break
                    if img_el:
                        imagem = img_el.get_attribute("src") or img_el.get_attribute("data-src") or ""

                    # Valor
                    valor = ""
                    preco_el = None
                    for sel in ["h3", "[data-testid='product-card-price']", ".price-vehicle"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            preco_el = els[0]
                            break
                    if preco_el:
                        valor = preco_el.text.split("\n")[0].strip()

                    # KM
                    km = "N/A"
                    detalhes = card.find_elements(By.CSS_SELECTOR, ".mui-rsig1c, .details, [class*='km'], li")
                    if detalhes:
                        try:
                            km = detalhes[0].text.strip()
                        except:
                            pass

                    # Local
                    local = ""
                    local_el = None
                    for sel in [".mui-12ksvqc", "[class*='location']", ".details"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            local_el = els[0]
                            break
                    if local_el:
                        local = local_el.text.strip()

                    # Link
                    link = ""
                    a_el = None
                    for sel in ["a", "[data-testid='product-card-anchor']"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            a_el = els[0]
                            break
                    if a_el:
                        href = a_el.get_attribute("href") or a_el.get_attribute("data-href") or ""
                        if href and href.startswith("/"):
                            href = "https://seminovos.localiza.com" + href
                        link = href

                    if nome:
                        add_dado({
                            "Nome do Carro": nome,
                            "Valor": valor,
                            "KM": km,
                            "Localização": local,
                            "Imagem": imagem,
                            "Link": link,
                            "Portal": "Localiza"
                        })
                        encontrados_total += 1
                except Exception:
                    continue

            # Tentativa de proxima pagina
            page += 1
            if page > 20:
                break

        logar(f"[LOCALIZA] Coletados {encontrados_total} itens.")
        driver.quit()
    except Exception as e:
        logar(f"[ERRO] Localiza - Erro: {str(e)}")


def scraping_unidas(filtros):
    try:
        options = Options()
        options.headless = True
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        driver = webdriver.Firefox(service=Service(), options=options)

        page = 1
        encontrados_total = 0

        # Build filter path according to provided filters
        marca_slug = slugify(filtros.get('marca') or '')
        modelo_slug = slugify(filtros.get('modelo') or '')
        carroceria_slug = slugify(filtros.get('carroceria') or '')

        # Normalize numeric filters (try several possible keys)
        def _num(key_variants, default=None):
            for k in key_variants:
                v = filtros.get(k)
                if v is not None and v != "":
                    try:
                        return int(v)
                    except Exception:
                        try:
                            return int(str(v).replace('.', '').replace(',', ''))
                        except Exception:
                            return None
            return default

        price_min = _num(['precoMin', 'preco_min', 'precoMin'])
        price_max = _num(['precoMax', 'preco_max', 'precoMax'])
        km_min = _num(['kmMin', 'km_min', 'kmMin'])
        km_max = _num(['kmMax', 'km_max', 'kmMax'])
        ano_min = _num(['anoMin', 'ano_min', 'anoMin'])
        ano_max = _num(['anoMax', 'ano_max', 'anoMax'])

        # Build path prioritizing filters so they apply even without carroceria
        path_parts: list[str] = []

        # Prices first
        if price_min is not None:
            path_parts.append(f"valorini-{price_min}")
        if price_max is not None:
            path_parts.append(f"valorfim-{price_max}")

        # KM next
        if km_min is not None:
            path_parts.append(f"kmini-{km_min}")
        if km_max is not None:
            path_parts.append(f"kmfim-{km_max}")

        # Year: if only min provided, mirror to anofim as well
        if ano_min is not None and (ano_max is None):
            ano_max = ano_min
        if ano_min is not None:
            path_parts.append(f"anoini-{ano_min}")
        if ano_max is not None:
            path_parts.append(f"anofim-{ano_max}")

        # Then optional brand/model
        if marca_slug:
            path_parts.append(marca_slug)
        if modelo_slug:
            path_parts.append(modelo_slug)

        # Optional location: avoid adding default BH to keep generic filtering working
        cidade_raw = filtros.get('cidade') or filtros.get('cidade_id') or filtros.get('cidadeId') or ''
        if cidade_raw:
            slug_cidade = slugify(cidade_raw)
            if slug_cidade and slug_cidade not in ['belo-horizonte', 'bh']:
                city_unidas_mapping = {
                    'contagem': 'contagem-contagem-mg',
                    'contagem-mg': 'contagem-contagem-mg',
                    'betim': 'betim-betim-mg',
                    'betim-mg': 'betim-betim-mg'
                }
                path_parts.append(city_unidas_mapping.get(slug_cidade, slug_cidade))

        # Finally carroceria if provided
        if carroceria_slug:
            path_parts.append(f"categoria-{carroceria_slug}")

        base_path = "/".join(path_parts)
        if base_path:
            base_prefix = f"https://seminovos.unidas.com.br/veiculos/{base_path}"
        else:
            base_prefix = "https://seminovos.unidas.com.br/veiculos"

        # Ensure base_prefix does not end with a trailing slash (so query params start with ?)
        if base_prefix.endswith('/'):
            base_prefix = base_prefix.rstrip('/')

        while not should_stop():
            url = f"{base_prefix}?page={page}&perpage=24&order=destaque:desc&layout=grid"
            logar(f"[UNIDAS] Acessando: {url}")
            driver.get(url)
            time.sleep(3)

            # Fecha possiveis modais de geolocalizacao
            try:
                modals = driver.find_elements(By.CLASS_NAME, "geo-modal-close")
                for modal in modals:
                    try:
                        driver.execute_script("arguments[0].scrollIntoView(true);", modal)
                        time.sleep(0.5)
                        modal.click()
                        time.sleep(0.5)
                    except Exception:
                        try:
                            driver.execute_script("arguments[0].click();", modal)
                        except Exception:
                            pass
            except Exception:
                pass

            # Apply location filter by opening the geo modal and typing city (if provided)
            cidade_raw = filtros.get('cidade') or filtros.get('cidade_id') or filtros.get('cidadeId') or ''
            if cidade_raw:
                try:
                    # click the location input to open modal
                    clicked = False
                    for sel in ['.location-input', '.location-content', '.container-input-geo', '.location-selected']:
                        try:
                            el = driver.find_element(By.CSS_SELECTOR, sel)
                            driver.execute_script("arguments[0].scrollIntoView(true);", el)
                            time.sleep(0.3)
                            el.click()
                            clicked = True
                            time.sleep(0.6)
                            break
                        except Exception:
                            continue

                    # If modal opened, find the input and type city, then confirm
                    if clicked:
                        try:
                            # normalize city text for typing
                            city_to_type = str(cidade_raw)
                            inp = WebDriverWait(driver, 3).until(EC.presence_of_element_located((By.ID, 'geo-city-select')))
                            driver.execute_script("arguments[0].value = ''; arguments[0].dispatchEvent(new Event('input'))", inp)
                            time.sleep(0.2)
                            inp.send_keys(city_to_type)
                            time.sleep(1.0)
                            # trigger input event via JS to notify frameworks
                            driver.execute_script("var e = new Event('input', {bubbles:true}); document.getElementById('geo-city-select').dispatchEvent(e);")
                            time.sleep(1.0)

                            # Try to select first suggestion if appears
                            try:
                                first_sugg = driver.find_element(By.CSS_SELECTOR, '.geo-modal-list li, .suggestion-item, .vue-geo-suggestion')
                                driver.execute_script("arguments[0].scrollIntoView(true);", first_sugg)
                                time.sleep(0.2)
                                first_sugg.click()
                                time.sleep(0.4)
                            except Exception:
                                # fallback: press Enter
                                try:
                                    inp.send_keys('\n')
                                    time.sleep(0.5)
                                except Exception:
                                    pass

                            # click confirm button if enabled
                            try:
                                confirm = driver.find_element(By.CSS_SELECTOR, '.geo-modal-button-confirm')
                                if confirm and confirm.is_enabled():
                                    driver.execute_script("arguments[0].click();", confirm)
                                    time.sleep(0.8)
                            except Exception:
                                pass
                        except Exception:
                            pass
                except Exception:
                    pass

            # Track count before processing page to detect no-new-results condition
            before_count = encontrados_total

            cards = driver.find_elements(By.CSS_SELECTOR, ".new-card, .card, [class*='vehicle-card']")
            if not cards:
                logar("[UNIDAS] Nenhum card encontrado nesta página. Encerrando.")
                break

            for card in cards:
                if should_stop():
                    break
                try:
                    # Nome (junta nome + info)
                    nome = ""
                    nome_parts = []
                    for sel in [".name-vehicle", ".info-vehicle", "h2", "h3", ".title", ".vehicle-name"]:
                        for el in card.find_elements(By.CSS_SELECTOR, sel):
                            t = el.text.strip()
                            if t and t not in nome_parts:
                                nome_parts.append(t)
                    nome = (" ".join(nome_parts)).strip()

                    # Imagem
                    imagem = ""
                    img_el = None
                    for sel in [".card-image", "img", "picture img"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            img_el = els[0]
                            break
                    if img_el:
                        imagem = img_el.get_attribute("src") or img_el.get_attribute("data-src") or ""

                    # Valor
                    valor = ""
                    preco_el = None
                    for sel in [".price-vehicle", "[class*='price']", "h3", "strong.price"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            preco_el = els[0]
                            break
                    if preco_el:
                        valor = preco_el.text.strip()

                    # KM e Local
                    km = "N/A"
                    local = ""
                    details = card.find_elements(By.CSS_SELECTOR, ".details, li, [class*='km'], [class*='local']")
                    if details:
                        try:
                            if len(details) > 1:
                                km = details[1].text.strip() or km
                                local = details[0].text.strip() or local
                            else:
                                for d in details:
                                    txt = d.text.lower()
                                    if 'km' in txt:
                                        km = d.text.strip()
                                    if any(k in txt for k in ['bh', 'belo', 'mg']):
                                        local = d.text.strip()
                        except:
                            pass

                    # Link
                    link = ""
                    a_el = None
                    for sel in ["a", "[data-testid='card-link']"]:
                        els = card.find_elements(By.CSS_SELECTOR, sel)
                        if els:
                            a_el = els[0]
                            break
                    if a_el:
                        link = a_el.get_attribute("href") or ""

                    if nome:
                        add_dado({
                            "Nome do Carro": nome,
                            "Valor": valor,
                            "KM": km,
                            "Localização": local,
                            "Imagem": imagem,
                            "Link": link,
                            "Portal": "Unidas"
                        })
                        encontrados_total += 1
                except Exception:
                    continue

            # If this page did not add any new items, stop to avoid infinite loops
            if encontrados_total == before_count:
                logar("[UNIDAS] Nenhum novo anúncio coletado nesta página. Encerrando.")
                break

            page += 1
            if page > 40:
                break

        logar(f"[UNIDAS] Coletados {encontrados_total} itens.")
        driver.quit()
    except Exception as e:
        logar(f"[ERRO] Unidas - Erro: {str(e)}")


def executar_scraping(filtros_json):
    global dados_carros, parar_scraping
    dados_carros = []
    parar_scraping = False

    try:
        logar(f"[DEBUG] JSON recebido: {repr(filtros_json)}")
        logar(f"[DEBUG] Tamanho: {len(filtros_json)} caracteres")

        if not filtros_json or filtros_json.strip() == '':
            logar("[ERRO] JSON vazio recebido")
            return json.dumps([])

        filtros = json.loads(filtros_json)

        logar("[INICIO] Iniciando scraping de carros...")

        allowed = set()
        portals = filtros.get('portals')
        if isinstance(portals, list) and portals:
            try:
                allowed = set([str(p) for p in portals])
            except Exception:
                allowed = set()

        def can(p: str) -> bool:
            return (len(allowed) == 0) or (p in allowed)

        if can('OLX'):
            scraping_olx(filtros)
        if can('Webmotors'):
            scraping_webmotors(filtros)
        if can('Mercado Livre'):
            scraping_mercado_livre(filtros)
        if can('Seminovos'):
            scraping_seminovos(filtros)
        if can('Localiza'):
            scraping_localiza(filtros)
        if can('Unidas'):
            scraping_unidas(filtros)

        if dados_carros:
            df = pd.DataFrame(dados_carros)
            df.to_excel("anuncios_carros.xlsx", index=False)
            logar(f"[OK] Planilha 'anuncios_carros.xlsx' gerada com {len(dados_carros)} carros.")
            try:
                print("EVENT_EXCEL_SAVED:anuncios_carros.xlsx")
                sys.stdout.flush()
            except Exception:
                pass

            return json.dumps(dados_carros, ensure_ascii=False)
        else:
            logar("[AVISO] Nenhum carro encontrado.")
            return json.dumps([])

    except Exception as e:
        logar(f"[ERRO] Erro geral: {str(e)}")
        return json.dumps([])

if __name__ == "__main__":
    if len(sys.argv) > 1:
        filtros_json = sys.argv[1]
        resultado = executar_scraping(filtros_json)
        print("RESULTADO_JSON:" + resultado)
    else:
        logar("[ERRO] Uso: python car_scraper.py '{\"ano_min\": 2014, \"preco_max\": 20000}'")
