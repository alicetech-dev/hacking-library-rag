import markdown
import re
from pygments.formatters import HtmlFormatter

def fix_broken_tables(text: str) -> str:
    """
    Repara tablas de Markdown rotas donde los bloques de código multilínea
    rompen la estructura de filas. Convierte esos bloques en HTML <code> de una sola línea.
    """
    lines = text.split('\n')
    processed_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        # Detectar inicio de fila de tabla rota con bloque de código
        # Heurística: Empieza con '|', contiene '```', y la cantidad de '```' es impar
        if stripped.startswith('|') and line.count('```') % 2 == 1:
            buffer_lines = [line]
            j = i + 1
            closed = False
            while j < len(lines):
                next_line = lines[j]
                buffer_lines.append(next_line)
                if '```' in next_line:
                    closed = True
                    i = j  # Avanzar el bucle principal
                    break
                j += 1
            
            if closed:
                full_block = "\n".join(buffer_lines)
                # Regex para capturar: (prefijo)(```lenguaje)(contenido)(```)(sufijo)
                match = re.search(r'(.*?)(```[\w]*)([\s\S]*?)(```)(.*)', full_block, re.DOTALL)
                if match:
                    prefix = match.group(1)
                    lang_tag = match.group(2)
                    code_content = match.group(3)
                    suffix = match.group(5)
                    
                    # Limpieza
                    if code_content.startswith('\n'):
                        code_content = code_content[1:]
                    if code_content.endswith('\n'):
                        code_content = code_content[:-1]
                        
                    # Reemplazar saltos de línea con <br> y pipes con entidad HTML
                    code_content_fixed = code_content.replace('\n', '<br>').replace('|', '&#124;')
                    
                    # Extraer lenguaje
                    lang = lang_tag.strip('`').strip()
                    class_attr = f' class="language-{lang}"' if lang else ''
                    
                    # Construir nueva línea única
                    new_line = f"{prefix}<code{class_attr}>{code_content_fixed}</code>{suffix}"
                    new_line = new_line.replace('\n', ' ')
                    
                    processed_lines.append(new_line)
                else:
                    processed_lines.extend(buffer_lines)
            else:
                processed_lines.append(line)
        else:
            processed_lines.append(line)
        
        i += 1
        
    return "\n".join(processed_lines)

def render_markdown_to_html(text: str) -> str:
    """
    Convierte texto Markdown a HTML con resaltado de sintaxis.
    Primero repara tablas rotas.
    """
    # Pre-procesamiento para arreglar tablas rotas
    text = fix_broken_tables(text)

    # Extensiones:
    # - fenced_code: para bloques de código con ```
    # - tables: para tablas
    # - codehilite: para resaltado de sintaxis con Pygments
    # - nl2br: para convertir saltos de línea en <br> (opcional, a veces útil)
    # - sane_lists: mejor manejo de listas
    
    extensions = [
        'fenced_code',
        'tables',
        'codehilite',
        'nl2br',
        'sane_lists'
    ]
    
    extension_configs = {
        'codehilite': {
            'css_class': 'highlight',
            'linenums': False,
            'use_pygments': True,
            'noclasses': False 
        }
    }
    
    html = markdown.markdown(text, extensions=extensions, extension_configs=extension_configs)
    return html

def get_pygments_css(style='monokai'):
    """
    Genera el CSS necesario para el resaltado de sintaxis.
    """
    formatter = HtmlFormatter(style=style, cssclass='highlight')
    return formatter.get_style_defs('.highlight')
