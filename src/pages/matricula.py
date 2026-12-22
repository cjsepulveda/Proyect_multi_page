import pathlib
from dash import dcc, html, Input, Output, callback, register_page
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import datetime
from datetime import timedelta

import numpy as np
import dash_bootstrap_components as dbc
# Importamos la función de actualización desde el archivo secundario llamado 
# generador_mapa.py, que se encuentra en la carpeta modulos dentro de pages.
from pages.modulos.generador_mapa import actualizar_mapa_comunas 


register_page(
    __name__,
    name='Matrícula',
    top_nav=True,
    path='/matricula'
)

PATH = pathlib.Path(__file__).parent
DATA_PATH = PATH.joinpath("data").resolve()

# Caching de datos para evitar leer el Excel en cada importación del módulo.
# La lectura se hará solo la primera vez que se necesiten los datos.

_df01 = _df02 = _df03 = _df04 = _df05 = _df06 = _df07= None
_tabla_proyeccion = None

DATA_STORE_CACHE = {}

def load_data_year():
    
    global DATA_STORE_CACHE
    data_year = [2026,2027]

    for year in data_year:
        workbook = DATA_PATH.joinpath(f'mat_{year}.xlsx')

        if not workbook.exists():
            continue

        DATA_STORE_CACHE[year] = {

            'df01': pd.read_excel(workbook, sheet_name='mat_2026'),
            'df02': pd.read_excel(workbook, sheet_name='proyeccion_2026'),
            'df03': pd.read_excel(workbook, sheet_name='genero'),
            
            'df05': pd.read_excel(workbook, sheet_name='origen_estudiantes'),
            'df06': pd.read_excel(workbook, sheet_name='origen_colegios'),
            'df07': pd.read_excel(workbook, sheet_name='com_est'),
            'df08': pd.read_excel(workbook, sheet_name='cantidad_cursos')
          }

        df09 = pd.read_excel(workbook, sheet_name='mat_time_nivel')
        df09['FECHA']= pd.to_datetime(df09['FECHA'], errors='coerce')
        DATA_STORE_CACHE[year]['df09'] = df09

        df04 = pd.read_excel(workbook, sheet_name='mat_time')
        df04['MATRICULA'] = pd.to_datetime(df04['MATRICULA'], errors='coerce')
        DATA_STORE_CACHE[year]['df04'] = df04

load_data_year()


def get_tabla_proyeccion(periodo_tabla):

    if not periodo_tabla or periodo_tabla not in DATA_STORE_CACHE:
            periodo_tabla = 2026
    
    data_user = DATA_STORE_CACHE[periodo_tabla]
         
    _df02 = data_user['df02']

    if periodo_tabla == 2027:
        name_table = "2027"
        name_table_before = "2026"

    elif periodo_tabla == 2026:
        name_table = "2026"
        name_table_before = "2025"

    else:
        name_table = "2026"
        name_table_before = "2025"

    # Formatear el DataFrame de proyección y construir la tabla Dash una sola vez.
    df02_redondeado = _df02.round({'% CRECIMIENTO': 3, '% ALCANZADO PROYECCIÓN': 3})
    df02_redondeado['% CRECIMIENTO'] = df02_redondeado['% CRECIMIENTO'].map('{:.2%}'.format)
    df02_redondeado['% ALCANZADO PROYECCIÓN'] = df02_redondeado['% ALCANZADO PROYECCIÓN'].map('{:.2%}'.format)
    df02_nuevo = df02_redondeado.rename(columns={'% CRECIMIENTO': f'VARIACION PORCENTUAL SAE {name_table} Y MATRÍCULA {name_table_before}',
                                                 'MATRÍCULA 2025': f'MATRÍCULA {name_table_before}',
                                                 'MATRÍCULA PROYECTADA 2026': f'MATRÍCULA PROYECTADA (SAE + ANOTATE) {name_table}',
                                                 'ESTUDIANTES ESPERADOS SAE 2026': f'ESTUDIANTES ESPERADOS SOLO SAE {name_table}',
                                                                                     
                                                 })

    _tabla_proyeccion = dbc.Table.from_dataframe(df02_nuevo,
                                               striped=True,
                                               bordered=True,
                                               hover=True,
                                               color='dark',
                                               className="align-middle",
                                               style={'width': '90%',
                                                      'margin': 'auto',
                                                      'textAlign': 'center'
                                                      })
    return _tabla_proyeccion


def calculate_origin(df_origen, unidad_edu=None):
    """Calcula los valores y la tabla de origen según la unidad educativa."""

    interno = df_origen['INTERNO'].sum()
    nuevo_sae = df_origen['NUEVO-SAE'].sum()
    anotate_lista = df_origen['ANOTATE-LISTA'].sum()
    categorias_origen = ['Interno', 'Nuevo SAE', 'Anotate Lista']
    valores_origen = [interno, nuevo_sae, anotate_lista]


    if unidad_edu == 'Corporacion':
        tabla_origen = df_origen.groupby('UE').sum().reset_index()
        tabla_origen = tabla_origen.drop(columns=['NIVEL'], errors='ignore')
        fila_extra_general = {'Origen': 'TOTAL', 'INTERNO': interno, 'NUEVO-SAE': nuevo_sae, 'ANOTATE-LISTA': anotate_lista}
        tabla_origen.rename(columns={'UE': 'Origen'}, inplace=True)


    else:
        tabla_origen = df_origen.copy()
        tabla_origen = tabla_origen.drop(columns=['UE'], errors='ignore')
        fila_extra_general = {'NIVEL': 'TOTAL', 'INTERNO': interno, 'NUEVO-SAE': nuevo_sae, 'ANOTATE-LISTA': anotate_lista}
        
    df_fila_extra_general = pd.DataFrame([fila_extra_general])
    tabla_origen= pd.concat([tabla_origen, df_fila_extra_general], ignore_index=True)
    tabla_origen['TOTAL NIVEL']=tabla_origen.select_dtypes(include='number').sum(axis=1)

    
    
    return categorias_origen, valores_origen, tabla_origen


def build_evolution_df(df_time, unidad_edu=None):
    """Crea el DataFrame de evolución de matrícula por fecha."""
    if unidad_edu and unidad_edu != 'Corporacion':
        df_filtered = df_time.query("UE == @unidad_edu").copy()
    else:
        df_filtered = df_time

    df_agg = df_filtered.groupby('MATRICULA').sum().reset_index()
    df_agg = df_agg.drop(columns=['UE'], errors='ignore')
    df_agg['accumulated'] = df_agg['ESTUDIANTES'].cumsum()
    return df_agg


def get_gender_counts(df_genero, unidad_edu=None):
    """Devuelve los conteos de género para la unidad educativa o la corporación."""
    if unidad_edu and unidad_edu != 'Corporacion':
        df_filtered = df_genero.query("`UNIDAD ACADÉMICA` == @unidad_edu")
    else:
        df_filtered = df_genero

    df_grouped = df_filtered.groupby('Sexo').sum().reset_index()
    df_grouped = df_grouped.drop(columns=['UNIDAD ACADÉMICA'], errors='ignore')
    df_dict = df_grouped.set_index('Sexo')['RECUENTO'].to_dict()
    return df_dict.get('F', 0), df_dict.get('M', 0)

def comparar_data_fecha(df_2026_time, unidad_edu=None):

    df_filter_time = df_2026_time[df_2026_time["FECHA"].between("2025-12-09", "2025-12-22")]
  
    
    if unidad_edu and unidad_edu != 'Corporacion':
        df_filter_time_query = df_filter_time.query("UNI_EDU == @unidad_edu")
        df_filter_drop = df_filter_time_query.drop(columns=['UNI_EDU', 'FECHA'], errors='ignore')
        df_filter_group = df_filter_drop.groupby('NIVEL')['MATRICULA'].sum().reset_index()
        total_label = 'GENERAL'
        label_col = 'NIVEL'

    else:
        df_filter_drop = df_filter_time.drop(columns=['NIVEL', 'FECHA'], errors='ignore')
        df_filter_group = df_filter_drop.groupby('UNI_EDU')['MATRICULA'].sum().reset_index()
        total_label = 'GENERAL'
        label_col = 'UNI_EDU'
       
    total_matricula = df_filter_group['MATRICULA'].sum()
    fila_total = {label_col: total_label, 'MATRICULA': total_matricula}
    df_total = pd.DataFrame([fila_total])
    df_filter_group = pd.concat([df_filter_group, df_total], ignore_index=True)
    


    return df_filter_group


def build_summary_df(df_source, unidad_edu=None):
    """Construye el DataFrame de resumen con fila GENERAL y calcula % Meta."""

    if unidad_edu and unidad_edu != 'Corporacion':
        df_filtered = df_source.query("UNI_EDU == @unidad_edu")
        df_clean = df_filtered.drop(columns=['UNI_EDU', '% META'], errors='ignore')
        graph_x_axes = 'NIVEL'
        color_bar = 'NIVEL'
        etiqueta = 'Niveles'
        total_label = 'GENERAL'
        label_col = 'NIVEL'
        
    else:
        df_filtered = df_source.groupby('UNI_EDU').sum().reset_index()
        df_clean = df_filtered.drop(columns=['NIVEL', '% META'], errors='ignore')
        graph_x_axes = 'UNI_EDU'
        color_bar = 'UNI_EDU'

        colors = ['#FF5733', '#33FF57', '#3357FF', '#F3FF33', '#FF33F3']

        etiqueta = 'Unidades Educativas'
        total_label = 'GENERAL'
        label_col = 'UNI_EDU'

    total_SAE_2026 = df_clean['SAE_2026'].sum()
    total_MAT_2026 = df_clean['MAT_2026'].sum()
    fila_total = {label_col: total_label, 'SAE_2026': total_SAE_2026, 'MAT_2026': total_MAT_2026}
    df_total = pd.DataFrame([fila_total])
    df_result = pd.concat([df_clean, df_total], ignore_index=True)
    df_result['% Meta'] = (df_result['MAT_2026'] / df_result['SAE_2026']) * 100

    return df_result, graph_x_axes, color_bar, etiqueta


def get_origin_school(df_institution, unidad_edu=None):
    """Construye el DataFrame para el colegio de origen de los estudiantes."""

    if unidad_edu and unidad_edu != 'Corporacion':
       df_filtered_institution= df_institution[(df_institution['ESTUDIANTES'] >= 10) & (df_institution['UE'] == unidad_edu)]
    else:
        df_filtered_institution = df_institution[df_institution['ESTUDIANTES'] >= 10]     
        
    return df_filtered_institution

def origin_city_student(df_city, unidad_edu=None):
    """Construye el DataFrame para la ciudad de origen de los estudiantes."""

    if unidad_edu and unidad_edu != 'Corporacion':
        df_filtered_city = df_city.query("UE == @unidad_edu").copy()
        df_grouped_city = df_filtered_city.sort_values('Estudiantes', ascending=False).reset_index(drop=True)
        
        total_estudiantes_comuna = df_filtered_city['Estudiantes'].sum()
        fila_total = {'UE': 'General', 'Comuna': 'Todas', 'Estudiantes': total_estudiantes_comuna}
        df_total = pd.DataFrame([fila_total])
        df_grouped_city = pd.concat([df_grouped_city, df_total], ignore_index=True)
        df_grouped_city.rename(columns={'UE': 'Origen'}, inplace=True)

    else:
        df_filtered_city = df_city.groupby('Comuna').sum().reset_index()
        df_filtered_city_corp=df_filtered_city.drop(columns=['UE'], errors='ignore')
        #agegar una columna nueva al inicio del data frame llamada Origen con el valor 'Corporación' para todas las filas
        df_filtered_city_corp.insert(0, 'Origen', 'Corporación')
        df_grouped_city = df_filtered_city_corp.sort_values('Estudiantes', ascending=False).reset_index(drop=True)
        
        total_estudiantes_comuna = df_city['Estudiantes'].sum()
        fila_total = {'Origen': 'General', 'Comuna': 'Todas', 'Estudiantes': total_estudiantes_comuna}
        df_total = pd.DataFrame([fila_total])
        df_grouped_city = pd.concat([df_grouped_city, df_total], ignore_index=True)
    

    return df_grouped_city



def cantidad_cursos_colegio(df_cursos, unidad_edu=None):
    """Construye el DataFrame para la cantidad de cursos por colegio."""

    if unidad_edu and unidad_edu != 'Corporacion':
        df_cantidad_cursos = df_cursos.query("UE == @unidad_edu").copy()
        
        # ordenar los valores de nivel básica segun el siguiente orden: 
        # PRE-KINDER, KINDER, 1BÁSICO, 2BÁSICO, 3BÁSICO, 4BÁSICO, 5BÁSICO, 6BÁSICO, 7BÁSICO, 8BÁSICO 
        # y los valores de nivel media segun el siguiente orden: 1MEDIO, 2MEDIO, 3MEDIO, 4MEDIO

        orden_basica = ['PRE-KINDER', 'KINDER', '1BÁSICO', '2BÁSICO', '3BÁSICO', '4BÁSICO', '5BÁSICO', '6BÁSICO', '7BÁSICO', '8BÁSICO']
        orden_media = ['1MEDIO', '2MEDIO', '3MEDIO', '4MEDIO']
        df_cantidad_cursos['NIVEL'] = pd.Categorical(df_cantidad_cursos['NIVEL'], categories=orden_basica + orden_media, ordered=True)
        df_cantidad_cursos = df_cantidad_cursos.sort_values('NIVEL').reset_index(drop=True)
          
        # Agregar fila total al final del dataframe, 
        # con el total de cursos para la unidad educativa seleccionada, 
        # y con el valor "General" en la columna UE, y "Todos" en la columna Cursos.
        total_cursos = df_cantidad_cursos['CURSOS'].sum()
        fila_total = {'UE': 'General', 'NIVEL': 'Todos', 'CURSOS': total_cursos}

        # Convertir la fila total en un DataFrame y concatenarla al DataFrame original
        df_total = pd.DataFrame([fila_total])
        df_cantidad_cursos = pd.concat([df_cantidad_cursos, df_total], ignore_index=True)

        # Renombrar columnas para que tengan un nombre más legible 
        # en la tabla de cantidad de cursos por colegio.
        df_cantidad_cursos.rename(columns={'UE': 'UNIDAD EDUCATIVA'}, inplace=True)
        df_cantidad_cursos.rename(columns={'CURSOS': 'N° de CURSOS'}, inplace=True)

    else:
        df_filtered_cursos = df_cursos.groupby('NIVEL').sum().reset_index()

        df_filtered_cursos_corp=df_filtered_cursos.drop(columns=['UE'], errors='ignore')

        # Agegar una columna nueva al inicio del data frame llamada Origen 
        # con el valor 'Corporación' para todas las filas
        df_filtered_cursos_corp.insert(0, 'Origen', 'Corporación')
        
        # Creamos el DataFrame final para la cantidad de cursos por colegio, 
        # con la columna Origen, y renombramos la columna NIVEL a GRADO 
        # para que sea más legible en la tabla de cantidad de cursos por colegio.
        df_cantidad_cursos = df_filtered_cursos_corp
        
        df_cantidad_cursos.rename(columns={'NIVEL': 'GRADO'}, inplace=True)

        # Agregar una columna nueva despues de origen llamada nivel con dos
        # valores, uno para basica y otro para media, 
        # segun corresponda, para luego usar esa columna 
        # como filtro en la tabla de cantidad de cursos por colegio.
        df_cantidad_cursos['NIVEL'] = df_cantidad_cursos['GRADO'].apply(lambda x: 
                                                                        'BÁSICA' if x in ['PRE-KINDER', 'KINDER', '1BÁSICO', '2BÁSICO', 
                                                                                          '3BÁSICO','4BÁSICO','5BÁSICO','6BÁSICO','7BÁSICO','8BÁSICO'] else 'MEDIA')
        # Cambiar de posición la columna NIVEL para que quede después de ORIGEN
        cols = df_cantidad_cursos.columns.tolist() # Obtener la lista de columnas
        cols = cols[:1] + cols[-1:] + cols[1:-1] # Reordenar la lista de columnas para mover 'NIVEL' después de 'Origen'
        df_cantidad_cursos = df_cantidad_cursos[cols] # Reordenar el DataFrame con la nueva lista de columnas

        # Ordenar data frame por la columna NIVEL
        df_cantidad_cursos = df_cantidad_cursos.sort_values('NIVEL', ascending=True).reset_index(drop=True)

        # Ordenar los valores de nivel básica segun el siguiente orden: 
        # PRE-KINDER, KINDER, 1BÁSICO, 2BÁSICO, 3BÁSICO, 4BÁSICO, 5BÁSICO, 6BÁSICO, 7BÁSICO, 8BÁSICO ylos valores de
        # nivel media segun el siguiente orden: 1MEDIO, 2MEDIO, 3MEDIO, 4MEDIO
        orden_basica = ['PRE-KINDER', 'KINDER', '1BÁSICO', '2BÁSICO', '3BÁSICO', '4BÁSICO', '5BÁSICO', '6BÁSICO', '7BÁSICO', '8BÁSICO']
        orden_media = ['1MEDIO', '2MEDIO', '3MEDIO', '4MEDIO']
        df_cantidad_cursos['GRADO'] = pd.Categorical(df_cantidad_cursos['GRADO'], categories=orden_basica + orden_media, ordered=True)
        df_cantidad_cursos = df_cantidad_cursos.sort_values('GRADO').reset_index(drop=True)

        # Agregar fila total al final del dataframe, 
        # con el total de cursos para la unidad educativa seleccionada, 
        # y con el valor "General" en la columna UE, y "Todos" en la columna Cursos.  
        total_cursos = df_cursos['CURSOS'].sum()
        fila_total = {'Origen': 'General', 'NIVEL': 'Todos', 'GRADO': 'Todos', 'CURSOS': total_cursos}
        df_total = pd.DataFrame([fila_total])
        df_cantidad_cursos = pd.concat([df_cantidad_cursos, df_total], ignore_index=True)
        df_cantidad_cursos.rename(columns={'CURSOS': 'N° de CURSOS'}, inplace=True)

    
    return df_cantidad_cursos

# Ruta de tu archivo
ruta_archivo = DATA_PATH.joinpath('mat_2026.xlsx')

# Obtener la hora de última modificación (timestamp Unix)
timestamp_mod = os.path.getmtime(ruta_archivo)

# Convertir a objeto datetime
fecha_mod = datetime.datetime.fromtimestamp(timestamp_mod)

# Ajustar Zona Horaria
fecha_menos_3h = fecha_mod + timedelta(hours=-3)

# Formatear como string legible (ej: '2025-12-11 10:30:00')
fecha_actualizada_menos_tres = fecha_menos_3h.strftime('%Y-%m-%d %H:%M:%S')

periodo_option = {
                    'MATRICULA 2027': 2027,
                    'MATRICULA 2026': 2026,
                    'COMPARACIÓN 2026-2027': 'COMPARAR'
                    
                 }

# 
# Valores que quieres bloquear temporalmente
bloqueados = [] 

# Lista de diccionarios para 'periodo_option' usando una lista por comprensión
periodo_option_dropdown = [{'label': k, 'value': v, 'disabled': v in bloqueados} 
                           for k, v in periodo_option.items()]

# Diccionario de Unidades Educativas
ue_options = {
                'CORPORACIÓN': 'Corporacion',
                'BÁSICA 1':'BÁSICA 1',
                'BÁSICA 2':'BÁSICA 2',
                'BÁSICA SAN FELIPE':'BÁSICA SF',
                'MEDIA LOS ANDES':'MEDIA LOS ANDES',
                'MEDIA SAN FELIPE':'MEDIA SAN FELIPE'}

# Lista de diccionarios para 'options' usando una lista por comprensión
ue_options_dropdown = [{'label': k, 'value': v} for k, v in ue_options.items()]

# Inicio aplicacion Dash
#app = Dash(__name__)
# server=app.server

# Diagrama de la aplicación y layout, con callback para actualizar gráficos según unidad educativa seleccionada en dropdown
def layout():    
    
    layout = html.Div(
        children=[
    
    # Marco para lista despegable UNIDAD EDUCATIVA y Fecha Actualización
        html.Div(children=[
    
    # Fecha Actualización
    html.Div(
            children=[
            html.Div("Última actualización", style={'textAlign': 'center', 'color': 'white', 'fontSize': '14px'}),
            html.Div(f"Fecha: {fecha_actualizada_menos_tres}", style={'fontSize': '18px', 'fontWeight': 'bold', 'textAlign': 'center','color': 'white'})
        ],
    ),

    # Lista despegable de UNIDAD EDUCATIVA
    html.Div(
        children=[
            html.Div(children='Unidad Educativa', className='menu-title'),
            dcc.Dropdown(
                id='unidades_educativas', 
                options=ue_options_dropdown,
                value='Corporacion',
                clearable=False,
                className='dropdown'
            ),
        ]),


    # Lista despegable de PERIODO
     html.Div(
            children=[
                html.Div(children='PERIODO', className='menu-title'),
                dcc.Dropdown(
                    id='periodo_mat', 
                    options=periodo_option_dropdown,
                    value=2027,
                    clearable=False,
                    className='dropdown'
                ),
            ]),
    
    ],
    className="menu",
    ),

    
    # Marcos para los gráficos y tablas (dcc.Graph estan incorporados en la función update_charts)

        # Contenedor del gráfico de matrícula por unidad educativa o nivel, con tarjetas de género.
        html.Div(id='grafico_matricula' , className="grafico_and_card"),

        # Contenedor de la tabla de cantidad de cursos por colegio
        html.Div(id='tabla_cursos' , className="tabla_cursos_contenedor"),
        
        # Contenedor del gráfico de evolución matricula por fecha.
        html.Div(id='grafico_evolucion' , className="grafico-evolucion"),

        # Contenedor del gráfico de torta y tabla con el origen de estudiantes matriculados,
        html.Div(id='grafico_origen' , className="grafico-origen-contenedor"),
   
        # Contenedor del mapa (se inicializa vacío, el callback lo dibuja)
        #html.Div(id='mapa_comunas', className="contenedor-mapa-comunas-tabla"),

        # Contenedor del gráfico de barras horizontales con los colegios de origen 
        # de los estudiantes matriculados,
        # con filtro por unidad educativa, mostrando solo los colegios que aportan 10 o más
        html.Div(id='grafico_colegios' , className="grafico-evolucion"),

        # Contenedor de la tabla de proyección, con el mismo filtro de unidad educativa,
        # para que se actualice junto al gráfico de matrícula por unidad educativa o nivel.
        html.Div(id='tabla_matricula' , className="wrapper"),
       
       
       
        ])

    return layout

# callback para filtrar gráfico segun unidad educativa
@callback(
        Output('grafico_matricula', 'children'),
        Output('grafico_evolucion', 'children'),
        Output('grafico_origen', 'children'),
        #Output('mapa_comunas', 'children'),
        Output('tabla_cursos', 'children'),
        Output('grafico_colegios','children'),
        Output('tabla_matricula','children'),
        [Input('unidades_educativas', 'value'),
         Input ('periodo_mat', 'value'),
         ]
        )

# función para trazar grafico de matricula
def update_charts(unidad_edu, periodo):

    
    if periodo == "COMPARAR":
        data_user = DATA_STORE_CACHE[2027]
        label_matricula = "2026-2027"
        
        

    else:
        data_user = DATA_STORE_CACHE[periodo]
        if periodo == 2027:
            label_matricula = "2027"
        else:
            label_matricula = "2026"
         


    # Control por si el valor del periodo tiene un diccionario vacio
    if not periodo or periodo not in DATA_STORE_CACHE:
        graph_comparar ='active'
        periodo = 2027
        data_user_2026 = DATA_STORE_CACHE[2026]
        data_user_2027 = DATA_STORE_CACHE[2027]
        _df01_2026 = data_user_2026['df01']
        _df01_2027 = data_user_2027['df01']
        _df09_2027 = data_user_2027['df09']

        level_2026, x_axes_2026, color_bar_2026, etiqueta = build_summary_df(_df01_2026, unidad_edu)
        level_2027, x_axes_2027, color_bar_2027, etiqueta = build_summary_df(_df01_2027, unidad_edu)

        
        level_2026_date = comparar_data_fecha(_df09_2027, unidad_edu)
        level_2026_date_new = level_2026_date.rename(columns={"MATRICULA": "MAT_2026"})
     

        level_2027_new = level_2027.drop(columns=['SAE_2026', '% Meta'], errors='ignore')

        level_2026_date_new['PERIODO'] = '2026'
        level_2026_date_new['PERIODO'] = level_2026_date_new['PERIODO'].astype(str)

        level_2027_new['PERIODO'] = '2027'
        level_2027_new['PERIODO'] = level_2027_new['PERIODO'].astype(str)

        level_2026['PERIODO'] = "2026"
        level_2026['PERIODO'] =level_2026['PERIODO'].astype(str)

        level_2027['PERIODO'] = "2027"
        level_2027['PERIODO'] =level_2027['PERIODO'].astype(str)

        #all_level_df = pd.concat([level_2026, level_2027], ignore_index=True)
        all_level_df = pd.concat([level_2026_date_new, level_2027_new], ignore_index=True)

        #print(all_level_df)

        
        
        if unidad_edu and unidad_edu != 'Corporacion':

            
            all_level_df_pivot = all_level_df.pivot( index ='NIVEL', columns ='PERIODO',
                                                            values = 'MAT_2026')
            all_level_df_pivot ['Variación %'] = (
                        (all_level_df_pivot['2027']-all_level_df_pivot['2026'])/all_level_df_pivot['2026']*100
                    )
            all_level_df_pivot['text_hover'] = all_level_df_pivot ['Variación %'].map('{:+.2f}%'.format)

            df_cleaned = all_level_df_pivot.reset_index().rename_axis(columns=None)

            if unidad_edu in ['BÁSICA 1', 'BÁSICA 2', 'BÁSICA SF']:

                # Etiqueta de la fila que quieres mover al principio (ejemplo: índice 2)
                fila_a_mover_01 = 9
                # Crear nueva lista de índices colocando la fila deseada primero
                nuevo_orden_01 = [fila_a_mover_01] + [
                    idx for idx in df_cleaned.index if idx != fila_a_mover_01
                ]

                # Reordenar el DataFrame
                df_cleaned = df_cleaned.loc[nuevo_orden_01]

                # Etiqueta de la fila que quieres mover al principio (ejemplo: índice 2)
                fila_a_mover_02 = 10
                # Crear nueva lista de índices colocando la fila deseada primero
                nuevo_orden_02 = [fila_a_mover_02] + [
                            idx for idx in df_cleaned.index if idx != fila_a_mover_02
                                ]
                # Reordenar el DataFrame
                df_cleaned = df_cleaned.loc[nuevo_orden_02]
                df_cleaned =df_cleaned.reset_index(drop=True)

            
            select_nivel_subject = df_cleaned
            graph_x_axes = 'NIVEL'
            alfa = ["2026", "2027"]
            color_bar =  ["#FFB300","#439B00"]
            width_bar = None
            

        else:
            
            all_level_df_pivot = all_level_df.pivot( index ='UNI_EDU', columns ='PERIODO',
                                                            values = 'MAT_2026')
            all_level_df_pivot ['Variación %'] = (
                        (all_level_df_pivot['2027']-all_level_df_pivot['2026'])/all_level_df_pivot['2026']*100
                    )
            all_level_df_pivot['text_hover'] = all_level_df_pivot ['Variación %'].map('{:+.2f}%'.format)

            df_cleaned = all_level_df_pivot.reset_index().rename_axis(columns=None)

            

            # Definir la posición de la fila a mover al final (ejemplo: posición 1)
            target_idx = 3

            # Crear una lista con el nuevo orden de índices
            new_order = [i for i in range(len(df_cleaned)) if i != target_idx] + [target_idx]

            # Reordenar el DataFrame
            df_cleaned = df_cleaned.iloc[new_order]
            df_cleaned =df_cleaned.reset_index(drop=True)
            
            
            select_nivel_subject = df_cleaned
            graph_x_axes = 'UNI_EDU'
            alfa = ["2026", "2027"]
            color_bar =  ["#FFB300","#439B00"]
            width_bar = None
        
        
        

    else:
        graph_comparar ='no_active'
        _df01 = data_user['df01']
        select_nivel_subject, graph_x_axes, _, etiqueta = build_summary_df(_df01, unidad_edu)
        width_bar = 0.5
        alfa = "MAT_2026"

        if unidad_edu == 'Corporacion':

            group_colors = {
                                'BÁSICA 1':"#C11007",
                                'BÁSICA 2':"#FFB300",
                                'BÁSICA SF':"#439B00",
                                'MEDIA LOS ANDES':"#7B3306",
                                'MEDIA SAN FELIPE':"#F0B13B",
                                'GENERAL': "#1447E6"
                            }
            colores_barras = [group_colors[cat] for cat in select_nivel_subject[graph_x_axes]]
        
        elif unidad_edu in ['BÁSICA 1', 'BÁSICA 2', 'BÁSICA SF']:

            group_colors ={
                                'PREKINDER':"#E7180B",
                                'KINDER':"#FF692A",
                                '1BÁSICO':"#FE9A37",
                                '2BÁSICO':"#7CCF35",
                                '3BÁSICO':"#37BC7D",
                                '4BÁSICO':"#3BB8DB",
                                '5BÁSICO':"#2B7FFF",
                                '6BÁSICO':"#8E51FF",
                                '7BÁSICO':"#E61876",
                                '8BÁSICO':"#F6339A",
                                'GENERAL': "#1447E6"
                                
                            }

            colores_barras = [group_colors[cat] for cat in select_nivel_subject[graph_x_axes]]

        else:

            group_colors = {
                                '1MEDIO':"#C11007",
                                '2MEDIO':"#009900",
                                '3MEDIO':"#FF8800",
                                '4MEDIO':"#6E11B0",
                                'GENERAL': "#1447E6"

                            }
        
            colores_barras = [group_colors[cat] for cat in select_nivel_subject[graph_x_axes]]    
    
    # Cargar datos del diccionario según el periodo elegido en la variable data_user
    
    # definir cada data frame que será utilizado en la construcción de los gráficos
    
    # _df02 = data_user['df02'] no es utilizado
    _df03 = data_user['df03']
    _df04 = data_user['df04']
    _df05 = data_user['df05']
    _df06 = data_user['df06']
    _df07 = data_user['df07']
    _df08 = data_user['df08']

      
    # Construir la tabla segun el periodo con la funcion get_tabla_proyeccion(periodo)
    tabla_proyecciones = get_tabla_proyeccion(periodo)
        

    if unidad_edu == 'Corporacion':
        origen_df = _df05
    else:
        origen_df = _df05.query("UE == @unidad_edu")

    # Creamos un diccionario inverso para obtener la etiqueta legible 
    # a partir del valor seleccionado en el dropdown
    inverse_dict = {v: k for k, v in ue_options.items()}

    # Extraer la etiqueta legible para el gráfico a partir del valor seleccionado en el dropdown
    label_graph = inverse_dict.get(unidad_edu) 

    """# Llamadas a las funciones def con sus respectivos filtros según la unidad educativa seleccionada,
    # para obtener los datos necesarios para cada gráfico.
    # Cada función tiene sus propios valores return, que se asignan a variables locales 
    # para luego construir cada gráfico."""
   
    # Funcion para dataframe de matrícula por unidad educativa o nivel, con fila adicional GENERAL
    # y calculo de % Meta alcanzada.
    # select_nivel_subject, graph_x_axes, color_bar, etiqueta = build_summary_df(_df01, unidad_edu)

    # Función para dataframe de evolución de matrícula por fecha, 
    # con acumulado de estudiantes matriculados,
    df_time_agrupado = build_evolution_df(_df04, unidad_edu)
    
    # Función para calcular el origen de los estudiantes matriculados
    # INTERNO, NUEVO-SAE, ANOTATE LISTA, con filtro por unidad educativa,
    categorias_origen, valores_origen, tabla_origen = calculate_origin(origen_df, unidad_edu)

    # Función para obtener el conteo de estudiantes por género, con filtro por unidad educativa,
    masculino_count, femenino_count = get_gender_counts(_df03, unidad_edu)

    # Función para obtener el DataFrame filtrado para el gráfico de barras horizontales 
    # del colegio de origen de los estudiantes matriculados.
    df_filtered_institution = get_origin_school(_df06, unidad_edu)

    # Función para obtener el DataFrame filtrado para el gráfico de mapa 
    # de las comunas de origen de los estudiantes matriculados,
    df_grouped_city = origin_city_student(_df07, unidad_edu)

    # funcion para obtener la cantidad de cursos por colegio, con filtro por unidad educativa
    df_cantidad_cursos = cantidad_cursos_colegio(_df08, unidad_edu)

    # Color específico para la barra del gráfico de matrícula por unidad educativa o nivel,
    # para que se destaque del resto de barras, y se mantenga el mismo color tanto 
    # para la barra de la unidad educativa o nivel seleccionado, 
    # como para la barra total GENERAL, que siempre se muestra al final del gráfico.
    color_03='blue'

    # Gráfico de matriculados por unidad educativa o nivel, con filtro por unidad educativa, 
    # con barra de colores diferenciada por unidad educativa o nivel, 
    # y con porcentaje de meta alcanzada en el tooltip.
    
    trace01 = make_subplots ( specs = [[{ "secondary_y" :  True }]])

    if graph_comparar  == 'active':
          
        for per_mat, color in zip(alfa, color_bar):
        
            trace01.add_trace(
                go.Bar(
                    x = select_nivel_subject[graph_x_axes],
                    y = select_nivel_subject[per_mat],
                    marker_color = color,
                    name = per_mat,
                    text = ["" if (pd.isna(v) or v == 0) else f"{int(v)}" for v in select_nivel_subject[per_mat]],
                    textposition = "outside",
                    textfont=dict(
                        size=14,                  # Tamaño de la fuente
                        color="black",            # Color del texto
                        #family="Arial",           # Tipo de letra (opcional)
                            ),
                    hovertemplate=[
                                            "" if v == 0 else "%{y}"
                                            for v in select_nivel_subject[per_mat]
                            ],
                    ),

                    secondary_y=False,
                )
            trace01.update_traces(
                  #hovertemplate =  "%{y}",
                  
            )

        trace01.add_trace(
                    go.Scatter(
                        x = select_nivel_subject[graph_x_axes],
                        y = select_nivel_subject['Variación %'],
                        name="% Variación",
                       
                        mode="lines+markers",
                        connectgaps=True,
                        line=dict(color="#5F5F5F", width=3),
                        marker=dict(color = "#ffffff", size = 12, 
                                            line=dict(width = 2,
                                            color = "#BB0000")),

                        #hovertemplate="%{y:.2f}%<extra></extra>"
                         
                        ),
                        secondary_y=True,
                        )


        max_y = max(
            max(trace.y)
            for trace in trace01.data
            if trace.y is not None and trace.yaxis in (None, "y")
            )

        max_y2 = max(
                    max(trace.y)
                    for trace in trace01.data
                    if trace.y is not None and trace.yaxis == "y2"
                    )
        
        trace01.update_yaxes(range=[0, max_y * 1.2], secondary_y=False)
        trace01.update_yaxes(
                    showgrid=False,      # Quita las líneas de cuadrícula horizontales
                    range = [-130, max_y2 * 1.2],
                    secondary_y=True      # Aplica el cambio exclusivamente al eje secundario
                        )
        fecha_pas = " 22/12/2025"
        fecha_actual = datetime.datetime.now().strftime("%d/%m/%Y")
        trace01.update_layout(
                        hoverlabel_font=dict(family='Roboto mono', weight='bold', size=15, color='black'),
                        hovermode="x unified",
                        font_family='Roboto mono',
                        title=f'Matrícula {label_matricula} - {label_graph} - {fecha_actual} - {fecha_pas}',
                        title_font_weight='bold',
                        title_font_size=20,
                        title_font_color = "black",
                        title_xanchor='left',
                        xaxis_type='category',
                        showlegend=False,
                        width=1020, height=380,
                        plot_bgcolor='white',
                        margin=dict(
                                    r=10,   
                                    l=50,    
                                    t=80,   
                                    b=40    
                                ),
                         yaxis2=dict(
                                title="Porcentaje de Admisión",
                                tickformat= ".2f",
                                ticksuffix="%",
                                overlaying="y",
                                side="right"
                                ),
   
                        )
        
    else:
        #print(select_nivel_subject) 
        trace01.add_trace(
                        go.Bar(
                            x = select_nivel_subject[graph_x_axes],
                            y = select_nivel_subject[alfa],
                            marker_color = colores_barras,
                            name = alfa,
                            text = select_nivel_subject[alfa],
                            customdata=np.stack(
                                (select_nivel_subject["SAE_2026"], select_nivel_subject["% Meta"]),
                                axis=-1,
                                ),
                            
                            ),
        
                            secondary_y=False,
                        )

   
        
    trace01.add_layout_image(                                 
                            source= "assets/logo_corp.png",
                            xref="paper", yref="paper",
                            x=0.85, 
                            y=1.1,
                            sizex=0.15, sizey=0.15,
                            xanchor="left", yanchor="bottom",                                
                            )

    if graph_comparar  == 'no_active':

        if periodo == 2027:
            label_per = "2027"
        else:
            label_per = "2026"

        trace01.update_traces(hovertemplate=
                            f'<b>SAE {label_per}: </b>%{{customdata[0]}}</b><br>'+
                            f'<b>Mat {label_per}: </b>%{{y:f}}<br>'+
                            '<b>% Meta  : </b>%{customdata[1]:.1f} %</b><br>'+
                             "<extra></extra>",
                            textfont_size=16, textangle=0, textposition="outside", cliponaxis=False,
                            textfont=dict(weight="bold"),
                            width = width_bar,
                            )

        trace01.update_layout(
                            hoverlabel_font=dict(family='Roboto mono', weight='bold', size=15, color='white'),
                            font_family='Roboto mono',
                            title=f'Matrícula {label_matricula} - {label_graph}',
                            title_font_weight='bold',
                            title_font_size=20,
                            title_font_color = "black",
                            title_xanchor='left',
                            xaxis_type='category',
                            showlegend=False,
                            width=1020, height=380,
                            plot_bgcolor='white',
                            margin=dict(
                                            r=10,   
                                            l=50,    
                                            t=80,   
                                            b=40    
                                        )   
                            )

    trace01.update_yaxes(tickfont_weight='normal', showgrid=True, tickfont_size=15,showline=False, ticks="",
                             tickfont=dict(color='gray'),
                             gridcolor='LightGray',
                             secondary_y=False,)
        
    trace01.update_xaxes(tickfont_weight='bold', tickfont_size=12, showline=False, ticks="")

    if periodo == 2027:
        label_mat_time = "2027"

    elif periodo == 2026:
        label_mat_time = "2026"

    else:
        label_mat_time = "2027"

    # Gráfico de evolución matricula por fecha, filtrado por unidad educativa, 
    # con acumulado de estudiantes matriculados en el eje y, y fecha de matrícula en el eje x.
    trace02 = px.line(df_time_agrupado, x='MATRICULA', y='accumulated', 
                      title=f'Matrícula {label_mat_time} - {label_graph}',
                      width=1280, height=500,
                      template="simple_white",
                      )
            
    trace02.update_traces(mode="markers+lines",
                          hovertemplate=
                           '<b>Matriculados: </b>%{y}</b>',
                          marker=dict(color=' #e74040'),
                          line=dict(width=2, color='#555555'),
                    )
    
    trace02.update_yaxes(tickfont_weight='normal', 
                         showgrid=True, 
                         tickfont_size=15,
                         showline=False, 
                         ticks="",
                         title_text="",
                         tickfont=dict(color='gray'))
    
    trace02.update_xaxes(tickfont_weight='bold', 
                         tickfont_size=12, 
                         showgrid=True, 
                         showline=True,
                         title_text="",
                         tickfont=dict(color='gray'))
    
    trace02.update_layout(
                         hoverlabel_font=dict(family='Roboto mono', weight='bold', size=14, color='black'),
                         font_family='Roboto mono',
                         title_font_weight='bold',
                         title_font_size=20,
                         title_xanchor='left',
                         showlegend=False,
                         hovermode="x unified",
                         
                         )
    
    # Gráfico de torta con el origen de los estudiantes matriculados: Interno, Nuevo SAE y Anotate Lista,
    # con filtro por unidad educativa.
    trace03=px.pie(values=valores_origen, names=categorias_origen, 
                         title=f'Origen Matrícula {label_mat_time} - {label_graph}',
                         labels={'names':'Origen','values':'Cantidad'},
                         width=650, height=490,
                         hole=0.4, 
                         template="simple_white", 
                         color_discrete_sequence=px.colors.qualitative.D3)
    
    trace03.update_traces(
                            textinfo='percent',
                            textfont=dict(
                            color='white',  
                            size=20,
                            weight='bold',
                        ),
                        )
    
    trace03.update_layout(
                         hoverlabel_font=dict(family='Roboto mono', weight='bold', size=15, color='white'),
                         font_family='Roboto mono',
                         title_font_weight='bold',
                         title_font_size=20,
                         title_xanchor='left',
                         autosize=False,
                         )
    
    if df_filtered_institution.empty:
        # Crear una figura vacía con el mensaje de alerta cuando 
        # no hay datos para mostrar en el gráfico de barras horizontales 
        # del origen de los estudiantes matriculados por colegio, 
        
        trace04 = go.Figure()
        trace04.update_layout(
                title=f'Origen Estudiantes, Matrícula {label_mat_time} (colegios que aportan 10 o más estudiantes)',
                title_font=dict(size=20, color="black", family="Roboto mono"),
                title_font_weight='bold',
                title_xanchor='left',
                width=1280, height=550,
                template="simple_white",
                xaxis={"visible": False},
                yaxis={"visible": False},
                annotations=[
                        {
                            "text": "No hay colegios externos que aporten 10 o más estudiantes para esta unidad educativa",
                             "x": 1.5,
                             "y": 0.5,
                            "yref": "paper",
                            "showarrow": False,
                            "font": {"size": 20, "color": "gray"},
                        }
                ],
    )
    else:    
    
        # Gráfico de barras horizontales con los colegios de origen de los estudiantes matriculados, 
        # con filtro por unidad educativa, mostrando solo los colegios que aportan 10 o más estudiantes.
        trace04 = px.bar(df_filtered_institution, x='ESTUDIANTES', y='PROCEDENCIA',
                     facet_col="UE", 
                     orientation='h', 
                     title=f'Origen Estudiantes, Matrícula {label_mat_time} (colegios que aportan 10 o más estudiantes)',
                     width=1280, height=550,
                     labels={'UE': 'Unidad Académica'},
                     color='UE',
                     color_discrete_sequence=px.colors.qualitative.G10,
                     template="plotly",
                     text_auto=True,
                     
                )
    
        trace04.update_yaxes(title_text="",
                         tickfont_weight='normal',
                         tickfont_size=14,
                         tickfont=dict(color='gray'),
                         
                         )
    
        trace04.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=14, color='black')))
    
        trace04.update_layout(
                         hoverlabel_font=dict(family='Roboto mono', weight='bold', size=12, color='white'),
                         title_font=dict(size=20, color="black", family="Roboto mono"),
                         title_font_weight='bold',
                         title_xanchor='left',
                         margin=dict(t=100),
                         yaxis_autorange='reversed',
                         )

        trace04.update_traces(
                           width=0.8,
                           textangle=0,  
                           textfont=dict(
                           color='white',
                           size=20,
                           family="Roboto mono",
                           weight='bold',
                           ),
                        )

    # Div con gráfico de matricula por unidad educativa o nivel, con tarjetas de genero.

    new_trace01 = [dcc.Graph(figure=trace01, config={"displayModeBar": False}, className="graph_bar")]
                   
                #    html.Div(children=[
                #             html.Div("Matrícula por género", style={'textAlign': 'left', 'color': 'gray', 'fontSize': '14px'}),

                #             html.Div(children=[
                #                      html.Div(
                #                          html.I(className="fa-solid fa-child"), className="bloque-azul"),
                #                      html.Div(f"{masculino_count}", className="bloque-gris"),
                                     
                #             ],
                #                 className="contenedor-icono-texto"),
                             
                #              html.Div(children=[
                #                      html.Div(
                #                          html.I(className="fa-solid fa-child-dress"), className="bloque-azul"),
                #                      html.Div(f"{femenino_count}", className="bloque-gris"),
                                     
                #             ],
                #                 className="contenedor-icono-texto"),
                            
                #             ],
                       
                #        className="card_contenedor")]
    
    # Div con gráfico de matricula por fecha filtrado según unidad educativa.

    newtrace02 = [dcc.Graph(figure=trace02, config={"displayModeBar": False}, className="graph_line")]
    
    # Tabla con el origen de los estuidantes, Interno, sae nuevo y anotate lista, 
    # para colocar al lado del gráfico de torta del origen de estudiantes matriculados. 
    # La función calculate_origin ya devuelve la tabla con el filtro aplicado 
    # según la unidad educativa seleccionada, por lo que aquí solo construimos la tabla Dash 
    # a partir del DataFrame filtrado que nos devuelve la función externa."
    tabla_origen_global= dbc.Table.from_dataframe(tabla_origen, 
                                                  striped=True, 
                                                  bordered=True, 
                                                  hover=True,
                                                  #color='light',                                               size='sm',
                                                  style={'width': '100%',
                                                      'margin': 'auto', 
                                                      'textAlign': 'center',
                                                      "fontSize": "14px",  
                                                      },
                                                  className="tabla-personalizada" # Agrega esta clase
                                                      )

    # Gráfico de torta y tabla con el origen de estudiantes matriculados, 
    # para colocar debajo del gráfico de evolución matricula por fecha
    newtrace03 = [dcc.Graph(figure=trace03, config={"displayModeBar": False}, className="graph_pie"),
                   html.Div(children=[
                            html.Div("Origen de Estudiantes Matriculados", style={'textAlign': 'center', 'color': 'gray', 'fontSize': '14px'}),
                            html.Div(tabla_origen_global),
                            ],
                            className="tabla_origen_contenedor"),
                    ]
    # Div para el gráfico de barras horizontales con los colegios de origen 
    # de los estudiantes matriculados, 
    # con filtro por unidad educativa, mostrando solo los colegios 
    # que aportan 10 o más estudiantes, para colocar debajo del gráfico de evolución matricula por fecha.

    newtrace04 = [dcc.Graph(figure=trace04, config={"displayModeBar": False}, className="graph_bar")]

    # Grafico con mapa de las comunas de origen de los estudiantes matriculados, 
    # con filtro por unidad educativa
    # La función actualizar_mapa_comunas se encarga de generar el mapa filtrado 
    # según la unidad educativa seleccionada, utilizando el DataFrame df_grouped_city 
    # que ya tiene aplicado el filtro correspondiente. 
    # Le pasamos el DataFrame filtrado y el label para que el título del mapa también 
    # se actualice según la unidad educativa seleccionada.
    # Le enviamos los datos filtrados a la función externa para generar el nuevo mapa
    trace05 = actualizar_mapa_comunas(df_grouped_city,label_graph)

    # Tabla comuna estudiantes para colocar al lado del mapa de las comunas, 
    # con el mismo filtro de unidad educativa, para que se actualice junto al mapa. 
    # La función externa solo devuelve el mapa, la tabla la construimos aquí mismo.
    tabla_comuna_estudiantes= dbc.Table.from_dataframe(df_grouped_city, 
                                               striped=True, 
                                               bordered=True, 
                                               hover=True,
                                               #color='light',
                                               size='sm',
                                               style={'width': '100%',
                                                      'margin': 'auto', 
                                                      'textAlign': 'center',
                                                      "fontSize": "14px",  
                                                      },
                                               className="tabla-personalizada" # Agrega esta clase
                                                      )
    # Div contenedor del mapa y la tabla de la cantidad de estudiantes por comuna, 
    # ambos con el mismo filtro de unidad educativa, para que se actualicen juntos.
    newtrace05= [dcc.Graph(figure=trace05, className="mapa_comunas_estudiantes"),
                 html.Div(children=[
                            html.Div("Comuna Estudiantes Matriculados", style={'textAlign': 'center', 'color': 'gray', 'fontSize': '14px'}),
                            html.Div(tabla_comuna_estudiantes),
                            ],
                            className="tabla_comuna_contenedor"),
                    ]
    
    tabla_cantidad_cursos= dbc.Table.from_dataframe(df_cantidad_cursos, 
                                               striped=True, 
                                               bordered=True, 
                                               hover=True,
                                               #color='light',
                                               size='sm',
                                               style={'width': '100%',
                                                      'margin': 'auto', 
                                                      'textAlign': 'center',
                                                      "fontSize": "14px",  
                                                      },
                                               className="tabla-personalizada" # Agrega esta clase
                                                      )
     
       
    

    return new_trace01, newtrace02, newtrace03, tabla_cantidad_cursos,  newtrace04, tabla_proyecciones #, tabla_proyecciones, newtrace05, 

# cargar en servidor
# if __name__ == '__main__':
#   app.run_server(debug=True)