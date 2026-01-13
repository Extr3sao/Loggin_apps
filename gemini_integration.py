"""
Integració amb Google Gemini AI per detecció automàtica d'elements de login
"""

import json
import re
import google.generativeai as genai
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from loguru import logger

from settings_manager import settings_manager
from utils import load_json_data, save_json_data, clean_html_for_ai

class GeminiAI:
    """Client per interaccionar amb Google Gemini AI"""
    
    def __init__(self):
        self.model = None
        self.cache = {}
        self.summary_cache = {}
        self.cache_enabled = settings_manager.get_settings().enable_cache
        
        # Inicialitzar Gemini
        self._setup_gemini()
        
        # Carregar caches si estan activades
        if self.cache_enabled:
            self._load_cache()
            self._load_summary_cache()
    
    def _setup_gemini(self):
        """Configura la connexió amb Gemini"""
        try:
            settings = settings_manager.get_settings()
            genai.configure(api_key=settings.gemini.api_key)
            self.model = genai.GenerativeModel(settings.gemini.model)
            logger.info("Gemini AI inicialitzat correctament")
            
        except Exception as e:
            logger.error(f"Error inicialitzant Gemini AI: {e}")
            raise
    
    def _load_cache(self):
        """Carrega la cache de selectores detectats"""
        cache_file = settings_manager.get_settings().get_selector_cache_path()
        if cache_file.exists():
            try:
                logger.debug(f"Carregant cache des de {cache_file}")
                self.cache = load_json_data(cache_file) or {}
                logger.info(f"Cache carregat: {len(self.cache)} entrades")
            except Exception as e:
                logger.warning(f"Error carregant cache: {e}")
                self.cache = {}

    def _load_summary_cache(self):
        """Carrega la cache de resums de pàgina"""
        cache_file = settings_manager.get_settings().get_summary_cache_path()
        if cache_file.exists():
            try:
                logger.debug(f"Carregant cache de resums des de {cache_file}")
                self.summary_cache = load_json_data(cache_file) or {}
                logger.info(f"Cache de resums carregat: {len(self.summary_cache)} entrades")
            except Exception as e:
                logger.warning(f"Error carregant cache de resums: {e}")
                self.summary_cache = {}
    
    def _save_cache(self):
        """Guarda la cache de selectores"""
        if self.cache_enabled:
            cache_file = settings_manager.get_settings().get_selector_cache_path()
            try:
                save_json_data(self.cache, cache_file)
                logger.debug(f"Cache guardat a {cache_file}")
            except Exception as e:
                logger.warning(f"Error guardant cache: {e}")

    def _save_summary_cache(self):
        """Guarda la cache de resums"""
        if self.cache_enabled:
            cache_file = settings_manager.get_settings().get_summary_cache_path()
            try:
                save_json_data(self.summary_cache, cache_file)
                logger.debug(f"Cache de resums guardat a {cache_file}")
            except Exception as e:
                logger.warning(f"Error guardant cache de resums: {e}")
    
    def _get_cache_key(self, html_content: str) -> str:
        """Genera una clau única per a la cache basada en l'HTML i la versió de l'app"""
        # Utilitzar una hash simple de l'HTML per la clau
        import hashlib
        from config import APP_VERSION
        
        # Incloure la versió de l'app per invalidar cache en actualitzacions
        content_to_hash = f"{html_content}_{APP_VERSION}"
        return hashlib.md5(content_to_hash.encode()).hexdigest()
    
    async def detect_login_selectors(self, html_content: str, url: str) -> Optional[Dict[str, Any]]:
        """Detecta selectores de login utilitzant Gemini AI"""
        
        if not settings_manager.get_settings().ai_enabled:
            logger.debug("IA desactivada. Ometent detecció de selectors amb Gemini.")
            return None

        clean_html = clean_html_for_ai(html_content)

        # Verificar cache primer
        if self.cache_enabled:
            cache_key = self._get_cache_key(clean_html)
            if cache_key in self.cache:
                logger.debug(f"Cache hit per URL {url}")
                cached_result = self.cache[cache_key]
                logger.info(f"Utilitzant selectores de cache per {url}")
                return cached_result
        
        # Si no hi ha cache, demanar a Gemini
        logger.debug(f"Cache miss per URL {url}, consultant Gemini AI...")
        prompt = self._build_detection_prompt(clean_html, url)
        
        try:
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                # Neteja i valida la resposta
                cleaned_response = response.text.strip()
                
                # Eliminar markdown si existeix
                if cleaned_response.startswith('```json'):
                    cleaned_response = re.sub(r'```json\s*', '', cleaned_response)
                    cleaned_response = re.sub(r'\s*```$', '', cleaned_response).strip()
                
                logger.debug(f"Resposta bruta de Gemini: {cleaned_response[:500]}...")
                # Parsear JSON
                ai_data = json.loads(cleaned_response)
                
                # Validar estructura
                if not self._validate_ai_response(ai_data):
                    logger.debug("La resposta de Gemini no ha passat la validació d'estructura.")
                    logger.warning("Resposta de Gemini no vàlida")
                    return None
                
                # Guardar sempre a la cache si la resposta té una estructura vàlida, encara que no trobi selectors
                if self.cache_enabled:
                    cache_key = self._get_cache_key(clean_html)
                    self.cache[cache_key] = ai_data
                    self._save_cache()
                logger.debug(f"Resposta de Gemini validada i guardada a cache.")
                
                logger.info(f"Gemini ha detectat selectores amb confiança: {ai_data.get('confidence', 0)}")
                return ai_data
            else:
                logger.warning("Gemini no ha retornat resposta")
                return None
                
        except json.JSONDecodeError as e:
            logger.error(f"Error parsejant JSON de Gemini: {e}")
            return None
        except Exception as e:
            logger.error(f"Error consultant Gemini: {e}")
            return None
    
    async def summarize_page_content(self, html_content: str) -> str:
        """
        Utilitza Gemini per resumir el contingut principal o missatge d'estat d'una pàgina.
        """
        if not settings_manager.get_settings().ai_enabled:
            logger.debug("IA desactivada. Ometent generació de resum de pàgina.")
            return ""

        clean_html = clean_html_for_ai(html_content)

        # Verificar cache de resums primer
        if self.cache_enabled:
            cache_key = self._get_cache_key(clean_html)
            if cache_key in self.summary_cache:
                cached_summary = self.summary_cache[cache_key]
                logger.info(f"Utilitzant resum de cache: '{cached_summary}'")
                return cached_summary

        prompt = f"""
Analitza el següent contingut HTML i extreu el missatge d'estat o el text més representatiu de la pàgina.
Busca missatges d'error, confirmació, accés denegat o qualsevol text que resumeixi el que l'usuari veu.

HTML:
{html_content}

INSTRUCCIONS:
1. Ignora menús de navegació, capçaleres i peus de pàgina genèrics.
2. Centra't en el contingut principal, especialment en alertes, missatges en requadres o text destacat.
3. Retorna NOMÉS el text del missatge principal, net i concís.
4. Si no trobes un missatge clar, retorna una cadena buida.

Exemples de què buscar:
- "Usuari sense accés"
- "S'ha denegat l'accés a l'aplicació"
- "Benvingut, [nom d'usuari]"
- "La seva sessió ha expirat"

Retorna el text exacte del missatge.
"""
        try:
            logger.debug("Demanant a Gemini un resum del contingut de la pàgina...")
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                summary = response.text.strip()
                logger.info(f"Resum de Gemini: '{summary}'")
                
                # Guardar a la cache de resums
                if self.cache_enabled:
                    cache_key = self._get_cache_key(clean_html)
                    self.summary_cache[cache_key] = summary
                    self._save_summary_cache()
                return summary
            return ""
        except Exception as e:
            logger.error(f"Error obtenint resum de Gemini: {e}")
            return ""

    def _build_detection_prompt(self, html_content: str, url: str) -> str:
        """Construeix el prompt per enviar a Gemini"""
        
        prompt = f"""
Analitza el següent HTML d'una pàgina de login i identifica els elements necessaris per a l'automatització de login.

URL: {url}

HTML:
{html_content}

INSTRUCCIONS:
1. Localitza el camp d'usuari/email (input per credentials d'usuari)
2. Localitza el camp de contrasenya (input de tipus password)
3. Localitza el botó de submit/send/login

RETORNA ÚNICAMENT un JSON vàlid amb aquesta estructura:
{{
  "userInput": "CSS selector per l'input d'usuari/email",
  "passwordInput": "CSS selector per l'input de contrasenya", 
  "submitButton": "CSS selector per el botó de submit",
  "alternativeSelectors": [
    "selectors alternatives per user input",
    "selectors alternatives per password input",
    "selectors alternatives per submit button"
  ],
  "confidence": 0.0-1.0 (nivell de confiança en la detecció),
  "analysis": "breu explicació de la detecció",
  "url": "{url}"
}}

CRITERIS:
- Prioritza selectors específics (#id, .class, [type="text"])
- Utilitza selectors robustos que funcionin en diferents navegadors
- Si trobes múltiples opcions, inclou-les com alternatives
- Assigna una confiança de 0.0 a 1.0 basada en la qualitat dels selectors trobats
- Si no pots identificar clarament els elements, retorna null per aquests camps

EXEMPLES de selectors vàlids:
- "#username"
- "input[name='email']"  
- ".login-button"
- "button[type='submit']"
"""
        
        return prompt
    
    def _validate_ai_response(self, ai_data: Dict[str, Any]) -> bool:
        """Valida que la resposta de Gemini tingui l'estructura esperada"""
        try:
            # Comprovar que té els camps principals
            required_fields = ['userInput', 'passwordInput', 'submitButton']
            if not all(field in ai_data for field in required_fields):
                logger.debug(f"Validació fallida: camps requerits {required_fields} no trobats a {ai_data.keys()}")
                return False
            
            # Validar que els selectors semblen vàlids CSS selectors
            for field in required_fields:
                selector = ai_data.get(field, None)
                # Permetre valors nuls, però si hi ha un valor, ha de ser una cadena
                if selector is not None and not isinstance(selector, str):
                    logger.debug(f"Validació fallida: el camp '{field}' té un valor no vàlid: {selector}")
                    return False
                logger.debug(f"Validant camp '{field}': '{selector}'")
                
                # Verificar que sembla un selector CSS vàlid
                if selector and not self._is_valid_css_selector(selector):
                    logger.debug(f"Selector '{selector}' no és un CSS selector vàlid.")
                    return False
            logger.debug("Camps principals i selectors validats.")
            # Validar confidence si existeix
            if 'confidence' in ai_data:
                try:
                    confidence = float(ai_data['confidence'])
                    if not (0.0 <= confidence <= 1.0):
                        return False
                except (ValueError, TypeError):
                    logger.debug("Validació fallida: 'confidence' no és un float vàlid.")
                    return False
            
            # Validar alternatives si existeixen
            if 'alternativeSelectors' in ai_data:
                if not isinstance(ai_data['alternativeSelectors'], list):
                    logger.debug("Validació fallida: 'alternativeSelectors' no és una llista.")
                    return False
            
            return True
            
        except Exception as e:
            logger.warning(f"Error validant resposta de Gemini: {e}")
            return False
    
    def _is_valid_css_selector(self, selector: str) -> bool:
        """Verifica si un selector sembla un CSS selector vàlid"""
        if not selector:
            return False
        
        # Patrons bàsics de selectors CSS vàlids
        valid_patterns = [
            r'^[#\.][\w\-\[\]\(\)]+',           # #id o .class
            r'^[a-zA-Z][\w\-\[\]\(\)>:]*',     # tag name
            r'^[a-zA-Z]*\[.*?\]',              # attribute selectors
            r'^[a-zA-Z]*:has-text\(.*?\)',     # :has-text
            r'^\[.*?\]',                       # attribute only
            r'^[*]',                           # wildcard
            r'^:.*',                          # pseudo-selectors
        ]
        
        selector = selector.strip()
        for pattern in valid_patterns:
            if re.match(pattern, selector):
                return True
        
        return False
    
    def get_cached_selectors(self, html_content: str) -> Optional[Dict[str, Any]]:
        """Obté selectores de la cache sense utilitzar IA"""
        if not self.cache_enabled:
            return None
        
        logger.debug(f"Intentant obtenir selectores de cache per HTML hash: {self._get_cache_key(html_content)}")
        cache_key = self._get_cache_key(html_content)
        return self.cache.get(cache_key)
    
    def clear_cache(self):
        """Neteja la cache de selectores"""
        self.cache = {}
        if self.cache_enabled:
            self.summary_cache = {}
            self._save_cache()
            self._save_summary_cache()
            logger.debug("Cache de selectores netejat i guardat.")
        logger.info("Cache de selectores netejat")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Obté estadístiques de la cache"""
        return {
            'enabled': self.cache_enabled,
            'entries': len(self.cache),
            'cache_file_exists': settings_manager.get_settings().get_selector_cache_path().exists()
        }
    
    async def analyze_login_page(self, html_content: str, url: str) -> Dict[str, Any]:
        """Anàlisi més detallada de la pàgina de login"""
        
        try:
            # Buscar primer a la cache
            cached_selectors = self.get_cached_selectors(html_content)
            if cached_selectors:
                logger.debug("Anàlisi de pàgina: Trobats selectores a la cache.")
                return {
                    'source': 'cache',
                    'selectors': cached_selectors,
                    'analysis': 'Selectores obtinguts de la cache'
                }
            
            # Si no està a la cache, utilitzar IA
            selectors = await self.detect_login_selectors(html_content, url)
            
            logger.debug(f"Anàlisi de pàgina: Selectores obtinguts de Gemini: {selectors}")
            if selectors:
                return {
                    'source': 'gemini_ai',
                    'selectors': selectors,
                    'analysis': 'Selectores detectats amb Gemini AI'
                }
            else:
                return {
                    'source': 'none',
                    'selectors': None,
                    'analysis': 'No s\'han pogut detectar selectores vàlids'
                }
                
        except Exception as e:
            logger.error(f"Error en anàlisi de pàgina de login: {e}")
            return {
                'source': 'error',
                'selectors': None,
                'analysis': f'Error: {str(e)}'
            }
    
    def test_gemini_connection(self) -> Tuple[bool, str]:
        """Prova la connexió amb Gemini i llista els models disponibles."""
        try:
            # 1. Llistar els models disponibles
            models = genai.list_models()
            
            model_list_str = "Models disponibles compatibles amb 'generateContent':\n\n"
            found_current_model = False
            compatible_models = []

            for model in models:
                if 'generateContent' in model.supported_generation_methods:
                    compatible_models.append(f"• {model.name}")
                    if model.name == settings_manager.get_settings().gemini.model:
                        found_current_model = True
            
            model_list_str += "\n".join(compatible_models)
            
            # 2. Comprovar el model actual
            current_model_name = settings_manager.get_settings().gemini.model
            
            if found_current_model:
                message = (
                    f"✅ Connexió OK!\n\n"
                    f"El model actual '{current_model_name}' és vàlid i compatible.\n\n"
                    f"{model_list_str}"
                )
                return True, message
            else:
                message = (
                    f"⚠️ Problema de configuració del model.\n\n"
                    f"El model actual '{current_model_name}' no s'ha trobat o no és compatible.\n\n"
                    f"Prova d'utilitzar un dels models de la llista al teu fitxer 'config.py' (línia 151 aprox.).\n\n"
                    f"{model_list_str}"
                )
                return False, message
                
        except Exception as e:
            error_message = str(e)
            if "API_KEY_INVALID" in error_message:
                return False, "❌ Error de connexió: La clau API de Gemini és invàlida. Revisa el fitxer .env."
            return False, f"❌ Error de connexió: {error_message}"

    async def analyze_test_failure(
        self, 
        error_message: str,
        screenshot_path: Path,
        html_content: str,
        selectors: Dict[str, str],
        url: str
    ) -> Optional[Dict[str, Any]]:
        """
        Analitza un error de test utilitzant Gemini i proposa correccions.
        
        Args:
            error_message: Missatge d'error capturat
            screenshot_path: Ruta a la captura de pantalla de l'error
            html_content: Contingut HTML de la pàgina
            selectors: Selectores que van fallar
            url: URL de la pàgina
            
        Returns:
            {
                "diagnosis": str,
                "suggested_selectors": {...},
                "suggested_actions": [...],
                "confidence": float,
                "auto_apply": bool,
                "explanation": str
            }
        """
        if not settings_manager.get_settings().ai_enabled:
            logger.debug("IA desactivada. Ometent anàlisi d'error.")
            return None

        try:
            # Carregar la imatge si existeix
            image_part = None
            if screenshot_path and screenshot_path.exists():
                import PIL.Image
                image = PIL.Image.open(screenshot_path)
                image_part = image
            
            # Neteja HTML
            clean_html = clean_html_for_ai(html_content)
            
            # Construir el prompt
            prompt = self._build_healing_prompt(error_message, clean_html, selectors, url)
            
            # Enviar a Gemini (amb o sense imatge)
            if image_part:
                logger.info("Enviant anàlisi d'error a Gemini amb captura de pantalla")
                response = self.model.generate_content([prompt, image_part])
            else:
                logger.info("Enviant anàlisi d'error a Gemini sense captura")
                response = self.model.generate_content(prompt)
            
            if response and response.text:
                cleaned_response = response.text.strip()
                
                # Eliminar markdown si existeix
                if cleaned_response.startswith('```json'):
                    cleaned_response = re.sub(r'```json\s*', '', cleaned_response)
                    cleaned_response = re.sub(r'\s*```$', '', cleaned_response).strip()
                
                logger.debug(f"Resposta d'anàlisi de Gemini: {cleaned_response[:300]}...")
                
                # Parsejar JSON
                healing_data = json.loads(cleaned_response)
                
                # Validar estructura
                if not self._validate_healing_response(healing_data):
                    logger.warning("Resposta d'anàlisi de Gemini no vàlida")
                    return None
                
                logger.info(f"Anàlisi completada amb confiança: {healing_data.get('confidence', 0)}")
                return healing_data
            else:
                logger.warning("Gemini no ha retornat resposta per l'anàlisi")
                return None
                
        except json.JSONDecodeError as e:
            logger.error(f"Error parsejant JSON d'anàlisi de Gemini: {e}")
            return None
        except Exception as e:
            logger.error(f"Error en anàlisi d'error amb Gemini: {e}")
            return None

    def _build_healing_prompt(self, error_message: str, html_content: str, selectors: Dict[str, str], url: str) -> str:
        """Construeix el prompt per a l'anàlisi d'errors"""
        
        prompt = f"""
Ets un expert en automatització de tests web amb Playwright.

CONTEXT:
- URL: {url}
- Error: {error_message}
- Selectores utilitzats (que han fallat):
  - Usuari: {selectors.get('userInput', 'N/A')}
  - Contrasenya: {selectors.get('passwordInput', 'N/A')}
  - Submit: {selectors.get('submitButton', 'N/A')}

HTML de la pàgina (simplificat):
{html_content[:3000] if html_content else "(HTML no disponible, basar-se en captura i error)"}...

He adjuntat una captura de pantalla de la pàgina actual (si està disponible).

TASCA:
Analitza l'error i la captura per:
1. Diagnosticar el problema (selector obsolet, canvi de UI, timeout, element no visible, etc.)
2. Proposar nous selectores CSS que funcionin
3. Suggerir accions alternatives si cal (per exemple, esperar més temps, fer scroll, etc.)

RETORNA ÚNICAMENT un JSON vàlid amb aquesta estructura:
{{
  "diagnosis": "Descripció detallada del problema detectat",
  "suggested_selectors": {{
    "userInput": "nou selector CSS o null si no cal canviar",
    "passwordInput": "nou selector CSS o null si no cal canviar",
    "submitButton": "nou selector CSS o null si no cal canviar"
  }},
  "suggested_actions": ["acció1", "acció2"],
  "confidence": 0.85,
  "auto_apply": true,
  "explanation": "Justificació de la proposta basada en l'anàlisi visual i de l'HTML"
}}

CRITERIS:
- Confiança 0.0-1.0 (estableix 0.7+ només si estàs molt segur de la solució)
- Selectores robustos (#id, [name], .class, [type])
- Si veus que el problema és un timeout o un element no visible, suggereix accions alternatives
- Si no pots diagnosticar amb certesa, retorna confidence < 0.5 i auto_apply: false
- Prioritza selectores específics sobre genèrics

EXEMPLES de selectors vàlids:
- "#username"
- "input[name='email']"
- ".login-form input[type='text']"
- "button[type='submit']"
"""
        return prompt

    def _validate_healing_response(self, healing_data: Dict[str, Any]) -> bool:
        """Valida que la resposta d'anàlisi tingui l'estructura esperada"""
        try:
            required_fields = ['diagnosis', 'suggested_selectors', 'confidence']
            if not all(field in healing_data for field in required_fields):
                logger.debug(f"Validació fallida: camps requerits no trobats")
                return False
            
            # Validar confidence
            try:
                confidence = float(healing_data['confidence'])
                if not (0.0 <= confidence <= 1.0):
                    logger.debug(f"Confidence fora de rang: {confidence}")
                    return False
            except (ValueError, TypeError):
                logger.debug("Confidence no és un float vàlid")
                return False
            
            # Validar suggested_selectors
            if not isinstance(healing_data.get('suggested_selectors'), dict):
                logger.debug("suggested_selectors no és un diccionari")
                return False
            
            return True
            
        except Exception as e:
            logger.warning(f"Error validant resposta d'anàlisi: {e}")
            return False

    async def generate_raw_content(self, prompt: str) -> str:
        """Genera contingut raw amb Gemini (per a ús genèric)"""
        try:
            response = self.model.generate_content(prompt)
            if response and response.text:
                return response.text.strip()
            return ""
        except Exception as e:
            logger.error(f"Error generant contingut amb Gemini: {e}")
            return ""
