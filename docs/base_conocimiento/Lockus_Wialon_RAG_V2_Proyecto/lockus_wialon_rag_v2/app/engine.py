"""Conservative retrieval; returns evidence, not invented vendor specifics."""
import re
from .db import query_docs,match_hardware

BRANDS=['Teltonika','Queclink','Concox','Jimi IoT','Galileosky','Meitrack','Suntech','Jointech','TOPFLYTECH']

def classify(text):
    t=text.casefold()
    if re.search(r'\b(donde est[aá]|ubicaci[oó]n actual|en tiempo real|mi veh[ií]culo|mi unidad|placa|ayer|recorrido de)\b',t):return 'live'
    if any(x in t for x in ['apagar motor','inmovilizar','bloquear motor','cortar combustible']):return 'sensitive_command'
    if any(x in t for x in ['compatible','compatibilidad','marca de gps','marcas de gps','modelo gps','modelo de gps']):return 'hardware'
    return 'knowledge'

def hardware_question(c,question):
    upper=question.upper()
    rows=c.execute("SELECT * FROM hardware WHERE product='Wialon Hosting'").fetchall()
    for r in rows:
        if re.search(r'(?<![A-Z0-9])'+re.escape(r['model'].upper())+r'(?![A-Z0-9])',upper):
            result=match_hardware(c,r['manufacturer'],r['model'])
            if result:
                item=result[0]
                return {'answer':f"El catálogo consultado registra {item['manufacturer']} {item['model']} para Wialon Hosting. La disponibilidad de funciones específicas debe verificarse según firmware, accesorios y configuración.", 'sources':[{'title':'Registro verificado de hardware','url':item['source_url'],'status':item['status']}], 'confidence':'verified_record','needs_human':False}
    return {'answer':'No tengo un registro verificado para ese modelo exacto en la base local. Esto NO significa que sea incompatible. Revisa el catálogo oficial e indica fabricante y modelo completo para una validación.', 'sources':[{'title':'Catálogo oficial','url':'https://wialon.com/es/gps-hardware','status':'external_reference'}], 'confidence':'insufficient','needs_human':True}

def ask(c, question):
    intent=classify(question)
    if intent=='sensitive_command':
        return {'intent':intent,'answer':'Por seguridad no ejecuto acciones remotas sobre vehículos. Comunícate con el operador autorizado de Lockus para validar la solicitud.', 'sources':[], 'confidence':'policy','needs_human':True}
    if intent=='live':
        return {'intent':intent,'answer':'Esta versión no está conectada a la cuenta de Wialon y no puede consultar vehículos en tiempo real. La integración requiere autenticar al cliente y validar sus unidades autorizadas.', 'sources':[], 'confidence':'not_connected','needs_human':True}
    if intent=='hardware':return {'intent':intent,**hardware_question(c,question)}
    hits=query_docs(c,question)
    # Avoid treating a weak multi-keyword overlap as a verified answer.
    if not hits or hits[0]['rank'] > -2.0:
        return {'intent':intent,'answer':'No encontré documentación suficiente para dar una respuesta verificada. Consulta soporte o la documentación oficial de Wialon.', 'sources':[], 'confidence':'insufficient','needs_human':True}
    best=hits[0]
    # Extractive mode, no LLM needed. Source provenance is explicit.
    answer=best['content'][:1100]
    return {'intent':intent,'answer':answer,'sources':[{'title':best['title'],'url':best['url'],'status':best['status']}], 'confidence':'source_excerpt' if best['status']=='reviewed' else 'unreviewed_faq','needs_human':best['status']!='reviewed'}
