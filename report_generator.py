"""
Generador de reports PDF i actualització d'Excel per GICAR Login Tester
Crea reports complets amb dades de tests i actualitza fitxers Excel
"""

import os
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
import traceback
import pandas as pd
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, 
    PageBreak, LongTable, KeepTogether
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.pdfgen import canvas
from PIL import Image as PILImage
from loguru import logger

from utils import generate_timestamp, format_file_size, get_screenshot_info, update_excel_with_results, find_latest_results_excel
from chart_generator import create_summary_chart, create_node_coverage_chart
from playwright_automation import LoginTestResult
from notifications import NotificationManager
from settings_manager import settings_manager


def format_time(seconds: float) -> str:
    """Formata segons a format llegible (mm:ss o hh:mm:ss)"""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.0f}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = seconds % 60
        return f"{hours}h {minutes:02d}m {secs:02.0f}s"

class PDFReportGenerator:
    """Generador de reports PDF professionals"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.custom_styles = {}
        self.settings = settings_manager.get_settings()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Configura estils personalitzats per al PDF"""
        self.custom_styles = {
            'title': ParagraphStyle(
                'CustomTitle',
                parent=self.styles['Title'],
                fontSize=18,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=colors.darkblue
            ),
            'heading': ParagraphStyle(
                'CustomHeading',
                parent=self.styles['Heading1'],
                fontSize=14,
                spaceAfter=12,
                spaceBefore=20,
                textColor=colors.darkgreen
            ),
            'subheading': ParagraphStyle(
                'CustomSubHeading',
                parent=self.styles['Heading2'],
                fontSize=12,
                spaceAfter=10,
                spaceBefore=15,
                textColor=colors.darkorange
            ),
            'normal': ParagraphStyle(
                'CustomNormal',
                parent=self.styles['Normal'],
                fontSize=10,
                spaceAfter=6,
                alignment=TA_JUSTIFY
            ),
            'code': ParagraphStyle(
                'CodeStyle',
                parent=self.styles['Code'],
                fontSize=9,
                fontName='Courier',
                backColor=colors.lightgrey,
                borderColor=colors.grey,
                borderWidth=1,
                borderPadding=5
            ),
            'status_ok': ParagraphStyle(
                'StatusOK', parent=self.styles['Normal'], textColor=colors.green, alignment=TA_CENTER
            ),
            'status_nok': ParagraphStyle(
                'StatusNOK', parent=self.styles['Normal'], textColor=colors.red, alignment=TA_CENTER
            ),
            'status_skipped': ParagraphStyle(
                'StatusSkipped', parent=self.styles['Normal'], textColor=colors.orange, alignment=TA_CENTER
            ),
            'gate_pass': ParagraphStyle(
                'GatePass', parent=self.styles['Normal'], textColor=colors.green, alignment=TA_CENTER, fontName='Helvetica-Bold'
            ),
            'gate_warn': ParagraphStyle(
                'GateWarn', parent=self.styles['Normal'], textColor=colors.orange, alignment=TA_CENTER, fontName='Helvetica-Bold'
            ),
            'gate_fail': ParagraphStyle(
                'GateFail', parent=self.styles['Normal'], textColor=colors.red, alignment=TA_CENTER, fontName='Helvetica-Bold'
            )
        }
    
    def generate_report(self, results: List[LoginTestResult], output_path: Path, run_metadata: Dict[str, Any]) -> bool:
        """Genera un report PDF complet"""
        try:
            logger.info(f"Generant report PDF a: {output_path}")
            
            # Crear document amb millores de mida
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=50,
                leftMargin=50,
                topMargin=50,
                bottomMargin=50
            )
            
            story = []
            
            # 1. Portada
            story.extend(self._create_cover_page(results, run_metadata))
            story.append(PageBreak())
            
            # 2. NOVA: Índex Clickable
            story.extend(self._create_table_of_contents(results))
            story.append(PageBreak())
            
            # 3. NOVA: Dashboard Visual d'Entrada
            story.extend(self._create_visual_dashboard(results))
            story.append(PageBreak())
            
            # 4. Resum executiu
            story.extend(self._create_executive_summary(results))
            story.append(PageBreak())
            
            # 5. Taula de resultats amb semàfor
            story.extend(self._create_results_table(results))
            story.append(PageBreak())
            
            # 6. Resultats detallats
            story.extend(self._create_detailed_results(results))
            
            # 7. Estadístiques
            story.extend(self._create_statistics_section(results))
            
            # 8. Quality Gates
            story.extend(self._create_quality_gates_section(results))
            
            # Construir PDF amb bookmarks
            doc.build(story, onFirstPage=self._add_page_header, onLaterPages=self._add_page_header)
            
            logger.info(f"Report PDF generat correctament: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error generant report PDF: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    def _add_page_header(self, canvas, doc):
        """Afegeix header i footer a cada pàgina"""
        canvas.saveState()
        
        # Header
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(colors.grey)
        canvas.drawString(50, A4[1] - 30, f"GICAR Tester | {self.settings.environment} | {datetime.now().strftime('%d/%m/%Y %H:%M')}")
        
        # Footer
        canvas.drawCentredString(A4[0] / 2, 30, f"Pàgina {doc.page}")
        canvas.drawString(A4[0] - 150, 30, "v1.1.0 | Confidencial")
        
        canvas.restoreState()
    
    def _create_table_of_contents(self, results: List[LoginTestResult]) -> List:
        """Crea un índex clickable del report"""
        elements = []
        
        elements.append(Paragraph("<b>📑 ÍNDEX</b>", self.custom_styles['title']))
        elements.append(Spacer(1, 0.3*inch))
        
        toc_data = [
            ['Secció', 'Descripció'],
            ['1. Dashboard Executiu', 'KPIs visuals i mètriques principals'],
            ['2. Resum Executiu', 'Visió general dels resultats'],
            ['3. Taula de Resultats', f'{len(results)} aplicacions testejades'],
            ['4. Resultats Detallats', 'Informació completa per aplicació'],
            ['5. Estadístiques', 'Anàlisi agregada de resultats'],
            ['6. Quality Gates', 'Indicadors de qualitat'],
        ]
        
        toc_table = Table(toc_data, colWidths=[2*inch, 4*inch])
        toc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2E86AB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F0F0F0')]),
        ]))
        
        elements.append(toc_table)
        return elements
    
    def _create_visual_dashboard(self, results: List[LoginTestResult]) -> List:
        """Crea un dashboard visual amb KPIs destacats i comparació"""
        elements = []
        
        elements.append(Paragraph("<b>📊 DASHBOARD EXECUTIU</b>", self.custom_styles['title']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Calcular KPIs actuals (suporta mode normal i mode nodes)
        total = len(results)
        
        # Comptar OK: 'OK' normal o 'COBERTURA TOTAL'/'COBERTURA PARCIAL' en mode nodes
        ok_count = sum(1 for r in results if r.login_status in ['OK', 'COBERTURA TOTAL', 'COBERTURA PARCIAL'])
        nok_count = sum(1 for r in results if r.login_status in ['NOK', 'SENSE COBERTURA','INCONCLUSIU'])
        skip_count = sum(1 for r in results if r.login_status == 'SKIPPED')
        
        success_rate = (ok_count / total * 100) if total > 0 else 0
        avg_time = sum(getattr(r, 'processing_time', 0) for r in results) / total if total > 0 else 0
        
        # Obtenir comparació amb execució anterior
        prev_data = self._get_previous_execution_data()
        delta_success = success_rate - prev_data.get('success_rate', success_rate)
        delta_time = avg_time - prev_data.get('avg_time', avg_time)
        
        # Icones de tendència
        trend_success = "⬆️" if delta_success > 0 else "⬇️" if delta_success < 0 else "➡️"
        trend_time = "⬇️" if delta_time < 0 else "⬆️" if delta_time > 0 else "➡️"
        
        # Color del delta
        color_success = "#28a745" if delta_success >= 0 else "#dc3545"
        color_time = "#28a745" if delta_time <= 0 else "#dc3545"  # Menys temps = millor
        
        # Crear targetes de KPIs amb comparació
        kpi_data = [
            [
                Paragraph(
                    f"<b><font size=24 color='#28a745'>🟢 {success_rate:.1f}%</font></b><br/>"
                    f"<font size=10>Taxa d'Èxit</font><br/>"
                    f"<font size=8 color='{color_success}'>{trend_success} {abs(delta_success):.1f}%</font>",
                    self.custom_styles['normal']
                ),
                Paragraph(
                    f"<b><font size=24>📊 {total}</font></b><br/>"
                    f"<font size=10>Tests Totals</font><br/>"
                    f"<font size=8>OK: {ok_count} | NOK: {nok_count}</font>",
                    self.custom_styles['normal']
                ),
                Paragraph(
                    f"<b><font size=24>⏱️ {avg_time:.1f}s</font></b><br/>"
                    f"<font size=10>Temps Mitjà</font><br/>"
                    f"<font size=8 color='{color_time}'>{trend_time} {abs(delta_time):.1f}s</font>",
                    self.custom_styles['normal']
                )
            ]
        ]
        
        kpi_table = Table(kpi_data, colWidths=[2*inch, 2*inch, 2*inch])
        kpi_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOX', (0, 0), (-1, -1), 2, colors.HexColor('#2E86AB')),
            ('GRID', (0, 0), (-1, -1), 1, colors.lightgrey),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8F9FA')),
            ('TOPPADDING', (0, 0), (-1, -1), 15),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 15),
        ]))
        
        elements.append(kpi_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Distribució de resultats amb barres visuals (no emojis per compatibilitat PDF)
        distrib_data = [
            ['Estat', 'Quantitat', '%', 'Indicador Visual'],
        ]
        
        # Afegir files amb Paragraphs per tenir colors
        if ok_count > 0:
            ok_bar = '█' * min(int(ok_count/total*20), 20) if total > 0 else ''
            ok_row = [
                Paragraph("<font color='#28a745'>● Correctes</font>", self.custom_styles['normal']),
                str(ok_count),
                f"{ok_count/total*100:.1f}%",
                Paragraph(f"<font color='#28a745'>{ok_bar}</font>", self.custom_styles['normal'])
            ]
            distrib_data.append(ok_row)
        
        if nok_count > 0:
            nok_bar = '█' * min(int(nok_count/total*20), 20) if total > 0 else ''
            nok_row = [
                Paragraph("<font color='#dc3545'>● Errors</font>", self.custom_styles['normal']),
                str(nok_count),
                f"{nok_count/total*100:.1f}%",
                Paragraph(f"<font color='#dc3545'>{nok_bar}</font>", self.custom_styles['normal'])
            ]
            distrib_data.append(nok_row)
        
        if skip_count > 0:
            skip_bar = '█' * min(int(skip_count/total*20), 20) if total > 0 else ''
            skip_row = [
                Paragraph("<font color='#6c757d'>○ Omesos</font>", self.custom_styles['normal']),
                str(skip_count),
                f"{skip_count/total*100:.1f}%",
                Paragraph(f"<font color='#6c757d'>{skip_bar}</font>", self.custom_styles['normal'])
            ]
            distrib_data.append(skip_row)
        
        distrib_table = Table(distrib_data, colWidths=[1.5*inch, 1*inch, 1*inch, 2.5*inch])
        distrib_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#495057')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F0F0F0')]),
        ]))
        
        elements.append(Paragraph("<b>Distribució de Resultats</b>", self.custom_styles['heading']))
        elements.append(distrib_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # NOVA: Aplicacions de Risc
        risky_apps = self._get_risky_applications(results)
        if risky_apps:
            elements.append(Paragraph("<b>🔴 APLICACIONS DE RISC (Acció Immediata)</b>", self.custom_styles['heading']))
            
            risk_data = [['#', 'Aplicació', 'Error', 'Recomanació']]
            for idx, app in enumerate(risky_apps[:5], 1):  # Top 5
                app_name = str(app['name']) if app['name'] else "N/A"
                risk_data.append([
                    str(idx),
                    app_name[:25] + '...' if len(app_name) > 25 else app_name,
                    app['error_type'],
                    app['recommendation'][:40] + '...' if len(app['recommendation']) > 40 else app['recommendation']
                ])
            
            risk_table = Table(risk_data, colWidths=[0.3*inch, 1.8*inch, 1.2*inch, 2.7*inch])
            risk_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#dc3545')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#ffe6e6'), colors.white]),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            
            elements.append(risk_table)
        
        return elements
    
    def _get_previous_execution_data(self) -> Dict[str, float]:
        """Obté dades de l'execució anterior des de la BD"""
        try:
            from database_manager import DatabaseManager
            
            db_manager = DatabaseManager(self.settings.db_path)
            recent_execs = db_manager.get_recent_executions(limit=2)
            
            if len(recent_execs) >= 2:
                prev_exec = recent_execs[1]  # La segona més recent
                return {
                    'success_rate': (prev_exec['success_count'] / prev_exec['total_tests'] * 100) if prev_exec['total_tests'] > 0 else 0,
                    'avg_time': prev_exec['duration'] / prev_exec['total_tests'] if prev_exec['total_tests'] > 0 else 0
                }
        except Exception as e:
            logger.debug(f"No s'ha pogut obtenir execució anterior: {e}")
        
        return {}
    
    def _get_risky_applications(self, results: List[LoginTestResult]) -> List[Dict[str, str]]:
        """Identifica aplicacions amb risc alt basant-se en errors crítics"""
        risky = []
        
        for result in results:
            if result.login_status == 'NOK':
                error_type = "⚠️ Desconegut"
                recommendation = "Revisar manualment"
                
                if result.error_message:
                    if "timeout" in result.error_message.lower():
                        error_type = "⏱️ Timeout"
                        recommendation = "Incrementar timeout a 45s"
                    elif "selector" in result.error_message.lower():
                        error_type = "🔧 Selector"
                        recommendation = "Actualitzar selector amb data-testid"
                    elif "network" in result.error_message.lower():
                        error_type = "🌐 Xarxa"
                        recommendation = "Verificar connectivitat i proxy"
                    elif "auth" in result.error_message.lower():
                        error_type = "🔒 Auth"
                        recommendation = "Revisar credencials i permisos"
                
                risky.append({
                    'name': str(result.nom_aplicacio) if result.nom_aplicacio else "N/A",
                    'error_type': error_type,
                    'recommendation': recommendation
                })
        
        return risky
    
    def _create_cover_page(self, results: List[LoginTestResult], run_metadata: Dict[str, Any]) -> List:
        """Crea la portada del report. Retorna sempre una llista."""
        elements = []
        
        # Títol principal
        title = Paragraph(f"<b>GICAR LOGIN TESTER</b><br/>Report d'Automatització", self.custom_styles['title'])
        elements.append(title)
        elements.append(Spacer(1, 0.5*inch))
        
        # Informació del report
        timestamp = generate_timestamp()
        info_data = [
            ['Data de generació:', timestamp],
            ['Total de tests:', str(len(results))],
            ['Entorn de proves:', self.settings.environment_display_name],
            ['Navegador:', self.settings.browser_type],
            ['Mode d\'execució:', 'Headless' if self.settings.headless else 'Visual']
        ]
        
        info_table = Table(info_data, colWidths=[2.5*inch, 3*inch])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(info_table)
        elements.append(Spacer(1, 0.3*inch))

        # Metadades de l'execució amb valors per defecte intel·ligents
        import getpass
        
        # Generar valors per defecte si no es proporcionen
        default_build_id = f"BUILD-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        default_user = getpass.getuser()
        default_start = results[0].timestamp if results and hasattr(results[0], 'timestamp') else datetime.now().isoformat()
        default_end = results[-1].timestamp if results and hasattr(results[-1], 'timestamp') else datetime.now().isoformat()
        
        exec_data = [
            ['Metadades d\'Execució', ''],
            ['ID de Build:', run_metadata.get('build_id', default_build_id)],
            ['Versió de l\'eina:', run_metadata.get('app_version', '1.1.0')],
            ['Usuari executor:', run_metadata.get('executor_user', default_user)],
            ['Inici de les proves:', run_metadata.get('start_time', default_start)],
            ['Fi de les proves:', run_metadata.get('end_time', default_end)],
        ]
        exec_table = Table(exec_data, colWidths=[2.5*inch, 3*inch])
        exec_table.setStyle(TableStyle([
            ('SPAN', (0, 0), (1, 0)),
            ('BACKGROUND', (0, 0), (1, 0), colors.darkgrey),
            ('TEXTCOLOR', (0, 0), (1, 0), colors.whitesmoke),
            ('GRID', (0, 1), (-1, -1), 1, colors.black),
        ]))
        elements.append(exec_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Versions de dependències
        if 'dependency_versions' in run_metadata:
            dep_data = [['Dependències Clau', 'Versió']]
            
            # Afegir versió del navegador
            dep_data.append(['Navegador (Chromium)', run_metadata.get('browser_version', 'N/A')])

            for dep, version in run_metadata['dependency_versions'].items():
                dep_data.append([dep, version])
            
            dep_table = Table(dep_data, colWidths=[2.5*inch, 3*inch])
            dep_table.setStyle(TableStyle([
                ('SPAN', (0, 0), (1, 0)),
                ('BACKGROUND', (0, 0), (1, 0), colors.darkgrey),
                ('TEXTCOLOR', (0, 0), (1, 0), colors.whitesmoke),
                ('GRID', (0, 1), (-1, -1), 1, colors.black),
            ]))
            elements.append(dep_table)

        # Descripció
        description = """
        <b>Aquest report presenta els resultats de les proves automatitzades de login GICAR executades per l'aplicació GICAR Login Tester.</b><br/><br/>
        Les proves inclouen la detecció automàtica d'elements de login, l'execució de credencials de test, la validació de l'èxit del login, i la documentació dels resultats amb captures de pantalla i metadades detallades.
        """
        desc_paragraph = Paragraph(description, self.custom_styles['normal'])
        elements.append(desc_paragraph)
        
        elements.append(PageBreak())
        return elements
    
    def _create_executive_summary(self, results: List[LoginTestResult]) -> List:
        """Crea el resum executiu. Retorna sempre una llista."""
        elements = []
        
        # Títol
        elements.append(Paragraph("Resum Executiu", self.custom_styles['heading']))
        
        # Calcular estadístiques (suporta mode normal i mode nodes)
        total_tests = len(results)
        ok_tests = sum(1 for r in results if r.login_status in ['OK', 'COBERTURA TOTAL', 'COBERTURA PARCIAL'])
        nok_tests = sum(1 for r in results if r.login_status in ['NOK', 'SENSE COBERTURA', 'INCONCLUSIU'])
        skipped_tests = sum(1 for r in results if r.login_status == 'SKIPPED')
        
        attempted_tests = ok_tests + nok_tests
        success_rate = (ok_tests / attempted_tests * 100) if attempted_tests > 0 else 0
        
        total_time = sum(r.processing_time for r in results)
        avg_time = total_time / total_tests if total_tests > 0 else 0
        
        summary_data = [
            ['Mètrica', 'Valor'],
            ['Total de tests executats', str(total_tests)],
            ['Tests OK', str(ok_tests)],
            ['Tests NOK (fallits)', str(nok_tests)],
            ['Tests Omesos', str(skipped_tests)],
            ['Taxa d\'èxit (sobre intentats)', f"{success_rate:.1f}%"],
            ['Temps total d\'execució', format_time(total_time)],
            ['Temps mitjà per test', format_time(avg_time)],
            ['Entorn de proves', self.settings.environment_display_name]
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 2.5*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(summary_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Interpretació dels resultats
        if success_rate >= 80:
            interpretation = f"<b>✅ RESULTATS POSITIUS:</b> La majoria de les aplicacions ({success_rate:.1f}%) permeten l'automatització de login amb èxit."
        elif success_rate >= 50:
            interpretation = f"<b>⚠️ RESULTATS MODERATS:</b> Un {success_rate:.1f}% de les aplicacions permeten l'automatització. Es recomana revisar els casos fallits."
        else:
            interpretation = f"<b>❌ RESULTATS PROBLEMÀTICS:</b> Només un {success_rate:.1f}% de les aplicacions permeten l'automatització. Es requereix atenció especial."
        
        interp_paragraph = Paragraph(interpretation, self.custom_styles['normal'])
        elements.append(interp_paragraph)
        
        # Inserir gràfic de resum
        result_dicts = [r.to_dict() for r in results]
        chart_data = create_summary_chart(result_dicts)
        if chart_data:
            elements.append(Spacer(1, 0.3 * inch))
            img = Image(chart_data, width=6.5 * inch, height=3.25 * inch)
            elements.append(img)
        else:
            warning_text = "⚠️ No s'ha pogut generar el gràfic de resum."
            elements.append(Paragraph(warning_text, self.custom_styles['normal']))

        elements.append(PageBreak())
        return elements
    
    def _create_results_table(self, results: List[LoginTestResult]) -> List:
        """Crea la taula de resultats resumida amb semàfor visual. Retorna sempre una llista."""
        elements = []
        
        elements.append(Paragraph("<b>📋 Taula de Resultats</b>", self.custom_styles['heading']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Capçaleres de taula
        headers = ['#', 'Aplicació', 'Estat', 'Login', 'Logout', 'Temps', 'Tipus Error']
        table_data = [headers]
        
        for idx, result in enumerate(results, 1):
            # Estats amb text simple (compatibilitat total PDF)
            if result.login_status in ['OK', 'COBERTURA TOTAL']:
                status_text = "[OK]"
                login_status = "OK" if result.login_status == 'OK' else "Cob. Total"
            elif result.login_status == 'COBERTURA PARCIAL':
                status_text = "[PARCIAL]"
                login_status = "Parcial"
            elif result.login_status == 'SKIPPED':
                status_text = "[OMÈS]"
                login_status = "Omès"
            else:  # NOK, SENSE COBERTURA, INCONCLUSIU
                status_text = "[NOK]"
                if result.login_status == 'SENSE COBERTURA':
                    login_status = "Sense Cob."
                elif result.login_status == 'INCONCLUSIU':
                    login_status = "Inconcl."
                else:
                    login_status = "NOK"
            
            # Icona per tipus d'error
            error_icon = ""
            if result.login_status == "NOK" and result.error_message:
                if "timeout" in result.error_message.lower():
                    error_icon = "⏱️ Timeout"
                elif "selector" in result.error_message.lower():
                    error_icon = "🔧 Selector"
                elif "network" in result.error_message.lower() or "net::" in result.error_message.lower():
                    error_icon = "🌐 Xarxa"
                elif "auth" in result.error_message.lower() or "login" in result.error_message.lower():
                    error_icon = "🔒 Auth"
                else:
                    error_icon = "⚠️ Altre"
            
            logout_status = result.logout_status if result.logout_status != "N/A" else "-"
            processing_time = format_time(result.processing_time) if hasattr(result, 'processing_time') else "N/A"
            
            # Convertir nom_aplicacio a string per evitar errors si és booleà o altre tipus
            nom_app = str(result.nom_aplicacio) if result.nom_aplicacio else "N/A"
            
            row = [
                str(idx),
                nom_app[:30] + '...' if len(nom_app) > 30 else nom_app,
                status_text,
                login_status,
                logout_status,
                processing_time,
                error_icon if error_icon else "-"
            ]
            table_data.append(row)
        
        # Crear taula amb estil millorat
        col_widths = [0.4*inch, 1.8*inch, 0.5*inch, 0.8*inch, 0.8*inch, 0.7*inch, 1*inch]
        table = LongTable(table_data, colWidths=col_widths, repeatRows=1)
        
        table.setStyle(TableStyle([
            # Header
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2E86AB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            # Contingut
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 1), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ]))
        
        elements.append(table)
        return elements
    
    def _create_detailed_results(self, results: List[LoginTestResult]) -> List:
        """Crea les seccions detallades per cada test. Retorna sempre una llista."""
        elements = []
        
        elements.append(Paragraph("Resultats Detallats", self.custom_styles['heading']))
        
        for i, result in enumerate(results):
            # Títol de secció
            section_title = f"Test {i+1}: {result.test_id} - {result.nom_aplicacio}"
            elements.append(Paragraph(section_title, self.custom_styles['subheading']))
            
            # Informació bàsica
            basic_info = f"""
            <b>URL:</b> {result.url}<br/>
            <b>Estat de login:</b> {
                '✅ Exitós' if result.login_status == 'OK' 
                else '✅ Cobertura Total' if result.login_status == 'COBERTURA TOTAL'
                else '⚠️ Cobertura Parcial' if result.login_status == 'COBERTURA PARCIAL'
                else '❌ Sense Cobertura' if result.login_status == 'SENSE COBERTURA'
                else '❔ Inconclusiu' if result.login_status == 'INCONCLUSIU'
                else '⚪️ Omès' if result.login_status == 'SKIPPED' 
                else '❌ Fallit'
            }<br/>
            <b>Estat de logout:</b> {result.logout_status}<br/>
            <b>Temps de processament:</b> {result.processing_time:.1f} segons<br/>
            <b>Títol de pàgina:</b> {result.page_title}<br/>
            """

            # Afegir el nou resum de la pàgina si existeix
            if result.page_summary:
                basic_info += f"<b>Resum de la pàgina (IA):</b> {result.page_summary}<br/>"
            
            basic_para = Paragraph(basic_info, self.custom_styles['normal'])
            elements.append(basic_para)
            
            # Mètriques de rendiment
            if result.performance:
                perf_text = "<b>Mètriques de rendiment:</b><br/>"
                for phase, duration in result.performance.items():
                    perf_text += f"• <b>{phase.replace('_', ' ').capitalize()}:</b> {duration:.2f}s<br/>"
                
                perf_para = Paragraph(perf_text, self.custom_styles['normal'])
                elements.append(perf_para)
                elements.append(Spacer(1, 0.1*inch))

            # Errors si n'hi ha
            if result.error_message:
                error_info = f"<b>❌ Error:</b> {result.error_message}"
                error_para = Paragraph(error_info, self.custom_styles['normal'])
                elements.append(error_para)

            # Fitxer HAR si existeix
            if result.har_path:
                har_info = f"<b>📦 Fitxer de diagnòstic de xarxa (HAR):</b> {Path(result.har_path).name}"
                error_para = Paragraph(har_info, self.custom_styles['normal'])
                elements.append(error_para)
            
            # Captures de pantalla
            if result.login_screenshot and isinstance(result.login_screenshot, str):
                screenshot_info = self._add_screenshot_section(result.login_screenshot, "Captura post-login", result.test_id)
                elements.extend(screenshot_info)
            
            if result.logout_screenshot and isinstance(result.logout_screenshot, str):
                screenshot_info = self._add_screenshot_section(result.logout_screenshot, "Captura logout", result.test_id)
                elements.extend(screenshot_info)
            
            # Passos executats
            if result.steps:
                elements.append(Paragraph("Passos executats:", self.custom_styles['subheading']))
                
                for step in result.steps:
                    step_text = f"• <b>{step.get('step', 'Desconegut')}</b>: {step.get('info', 'Sense informació')} ({step.get('status', 'Desconegut')})"
                    step_para = Paragraph(step_text, self.custom_styles['normal'])
                    elements.append(step_para)
            
        
            # Selector data si està disponible
            if result.selector_data:
                selector_info = self._format_selector_data(result.selector_data)
                elements.append(selector_info)

            # Informació de Cobertura de Nodes
            if result.node_coverage_info:
                elements.append(Paragraph("<b>Cobertura de Nodes:</b>", self.custom_styles['subheading']))
                
                info = result.node_coverage_info
                
                # Color coding per l'estat de cobertura
                status_val = info.get('status', 'N/A')
                status_color = colors.black
                if status_val == 'COBERTURA TOTAL':
                    status_color = colors.green
                elif status_val == 'COBERTURA PARCIAL':
                    status_color = colors.orange
                elif status_val in ['SENSE COBERTURA', 'INCONCLUSIU']:
                    status_color = colors.red
                
                status_paragraph = Paragraph(f"<b>{status_val}</b>", 
                                          ParagraphStyle('StatusNC', parent=self.custom_styles['normal'], textColor=status_color))

                # Crear taula resum i gràfic
                summary_data = [
                    [f"Percentatge: {info.get('ratio', 0)*100:.1f}%", f"Intents totals: {info.get('attempts', 0)}"],
                    [f"Nodes detectats: {info.get('seen', 0)} / {info.get('expected', 0)}", status_paragraph]
                ]
                
                # Generar gràfic
                chart_buf = create_node_coverage_chart(info)
                
                # Layout: Taula a l'esquerra, Gràfic a la dreta (si existeix)
                if chart_buf:
                    img = Image(chart_buf, width=2.5*inch, height=1.8*inch)
                    # Crear una taula contenidor per posar text i gràfic de costat
                    container_data = [[
                        Table(summary_data, colWidths=[2.5*inch, 2.5*inch], style=TableStyle([
                             ('GRID', (0,0), (-1,-1), 1, colors.grey),
                             ('BACKGROUND', (0,0), (-1,-1), colors.whitesmoke),
                             ('PADDING', (0,0), (-1,-1), 6),
                        ])),
                        img
                    ]]
                    container_table = Table(container_data, colWidths=[5.2*inch, 2.6*inch])
                    elements.append(container_table)
                else:
                    # Només taula resum si falla gràfic
                    sum_table = Table(summary_data, colWidths=[2.5*inch, 2.5*inch])
                    sum_table.setStyle(TableStyle([
                        ('GRID', (0,0), (-1,-1), 1, colors.grey),
                        ('BACKGROUND', (0,0), (-1,-1), colors.whitesmoke),
                    ]))
                    elements.append(sum_table)

                elements.append(Spacer(1, 0.1*inch))
                
                if result.detected_nodes:
                     elements.append(Paragraph(f"<b>Nodes trobats:</b> {', '.join(result.detected_nodes)}", self.custom_styles['normal']))
                     elements.append(Spacer(1, 0.1*inch))

                # Taula d'intents detallats
                if hasattr(result, 'node_attempts') and result.node_attempts:
                     elements.append(Paragraph("<b>Detall d'Intents:</b>", self.custom_styles['normal']))
                     
                     attempt_headers = ['#', 'Node ID', 'Estat', 'Temps (ms)', 'Mètode']
                     attempt_data = [attempt_headers]
                     
                     for att in result.node_attempts:
                         status_code = att.get('status_code', 0)
                         status_color = colors.green if status_code == 200 else colors.red
                         status_text = Paragraph(f"<font color={status_color}>{status_code}</font>", self.custom_styles['normal'])
                         
                         row = [
                             str(att.get('attempt_number', '-')),
                             att.get('node_id', 'N/A'),
                             status_text,
                             f"{att.get('response_time_ms', 0):.0f}",
                             att.get('detection_method', 'unknown')
                         ]
                         attempt_data.append(row)
                     
                     attempts_table = Table(attempt_data, colWidths=[0.5*inch, 2.5*inch, 1*inch, 1*inch, 1.5*inch])
                     attempts_table.setStyle(TableStyle([
                         ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                         ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                         ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                         ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                         ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                     ]))
                     elements.append(attempts_table)
                     elements.append(Spacer(1, 0.1*inch))
                     
                     # Estadístiques agregades per node
                     node_stats = _calculate_node_statistics(result.node_attempts)
                     if node_stats:
                         elements.append(Paragraph("<b>Estadístiques per Node:</b>", self.custom_styles['normal']))
                         
                         stats_headers = ['Node ID', 'Accessos', 'Temps Mitjà', 'Temps Min', 'Temps Max']
                         stats_data = [stats_headers]
                         
                         for stat in node_stats:
                             row = [
                                 stat['node_id'],
                                 str(stat['access_count']),
                                 f"{stat['avg_time_ms']/1000:.2f} s",
                                 f"{stat['min_time_ms']/1000:.2f} s",
                                 f"{stat['max_time_ms']/1000:.2f} s"
                             ]
                             stats_data.append(row)
                         
                         stats_table = Table(stats_data, colWidths=[2*inch, 1.2*inch, 1.2*inch, 1.2*inch, 1.2*inch])
                         stats_table.setStyle(TableStyle([
                             ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                             ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                             ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                             ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                             ('FONTSIZE', (0, 0), (-1, 0), 10),
                             ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                             ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                             ('GRID', (0, 0), (-1, -1), 1, colors.black),
                             ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                         ]))
                         elements.append(stats_table)
                         elements.append(Spacer(1, 0.2*inch))

                     
                     # Captures de pantalla dels intents
                     for att in result.node_attempts:
                         if att.get('screenshot_path'):
                             shot_path = att.get('screenshot_path')
                             node_id = att.get('node_id', 'unknown')
                             attempt_num = att.get('attempt_number', '?')
                             shot_info = self._add_screenshot_section(
                                 shot_path, 
                                 f"Captura Node {node_id} (Intent {attempt_num})", 
                                 result.test_id
                             )
                             elements.extend(shot_info)
            
            # Diagnòstic de detecció
            if 'detection_steps' in result.selector_data:
                detection_info = self._format_detection_steps(result.selector_data['detection_steps'])
                elements.extend(detection_info)

            # Separador entre tests
            elements.append(Spacer(1, 0.2*inch))
            
            # Pausa de pàgina per tests llargs
            if i < len(results) - 1:  # No afegir a l'últim
                elements.append(PageBreak())
        
        return elements
    
    def _add_screenshot_section(self, screenshot_path: str, title: str, test_id: str) -> List:
        """Afegeix una secció de captura de pantalla. Retorna sempre una llista."""
        elements = []
        
        try:
            img_path = Path(screenshot_path)
            if img_path.exists():
                # Obtenir informació de la imatge
                img_info = get_screenshot_info(img_path)
                
                # Afegir títol
                elements.append(Paragraph(f"<b>{title}</b>", self.custom_styles['subheading']))
                
                # Informació de la captura
                info_text = f"📸 {img_info['path']} | Mida: {img_info['size_mb']:.2f}MB | Modificada: {img_info['modified'][:19]}"
                info_para = Paragraph(info_text, self.custom_styles['normal'])
                elements.append(info_para)
                
                # Afegir imatge (escalar si és molt gran)
                try:
                    with PILImage.open(img_path) as pil_img:
                        img_width, img_height = pil_img.size
                        
                    # Escalar per ajustar a la pàgina (max 5 inches d'amplada)
                    max_width = 5 * inch
                    max_height = 4 * inch
                    
                    scale_width = max_width / img_width
                    scale_height = max_height / img_height
                    scale = min(scale_width, scale_height, 1.0)  # No ampliar mai
                    
                    final_width = img_width * scale
                    final_height = img_height * scale
                    
                    if img_path.suffix.lower() in ['.png', '.jpg', '.jpeg']:
                        img = Image(str(img_path), width=final_width, height=final_height)
                        elements.append(img)
                    else:
                        # Si no és una imatge vàlida, mostrar només la informació
                        pass
                        
                except Exception as e:
                    logger.warning(f"No s'ha pogut afegir la imatge {img_path}: {e}")
                    error_text = f"⚠️ No s'ha pogut carregar la captura de pantalla"
                    elements.append(Paragraph(error_text, self.custom_styles['normal']))
            else:
                elements.append(Paragraph(f"⚠️ {title}: Fitxer no trobat", self.custom_styles['normal']))
                
        except Exception as e:
            logger.error(f"Error processant captura de pantalla: {e}")
            elements.append(Paragraph(f"⚠️ Error processant {title}", self.custom_styles['normal']))
        
        elements.append(Spacer(1, 0.2*inch))
        return elements
    
    def _format_selector_data(self, selector_data: Dict) -> Paragraph:
        """Formateja les dades de selectors"""
        if not selector_data:
            return Paragraph("No hi ha dades de selectors disponibles.", self.custom_styles['normal'])
        
        selector_text = "<b>Selectors detectats:</b><br/>"
        
        for key, value in selector_data.items():
            if key == 'confidence':
                try:
                    selector_text += f"• <b>{key}</b>: {float(value):.2f}<br/>"
                except (ValueError, TypeError):
                    selector_text += f"• <b>{key}</b>: {value}<br/>"
            elif key == 'alternativeSelectors' and isinstance(value, list):
                selector_text += f"• <b>{key}</b>: {', '.join(value[:3])}{'...' if len(value) > 3 else ''}<br/>"
            else:
                selector_text += f"• <b>{key}</b>: {value}<br/>"
        
        return Paragraph(selector_text, self.custom_styles['normal'])

    def _format_detection_steps(self, steps: List[Dict]) -> List:
        """Formateja els passos de detecció per al report. Retorna sempre una llista."""
        if not steps:
            return []

        elements = [Paragraph("<b>Diagnòstic de Detecció:</b>", self.custom_styles['subheading'])]
        
        table_data = [['Mètode', 'Camp Usuari', 'Camp Contrasenya', 'Botó Submit']]
        
        for step in steps:
            method = step.get('method', 'Desconegut')
            result = step.get('result', {})
            user = result.get('userInput') or "<i>No trobat</i>"
            pwd = result.get('passwordInput') or "<i>No trobat</i>"
            submit = result.get('submitButton') or "<i>No trobat</i>"
            table_data.append([method, user, pwd, submit])

        detection_table = Table(table_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])
        detection_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(detection_table)
        return elements
    
    def _create_statistics_section(self, results: List[LoginTestResult]) -> List:
        """Crea la secció d'estadístiques i conclusions. Retorna sempre una llista."""
        elements = []
        
        elements.append(Paragraph("Estadístiques i Conclusions", self.custom_styles['heading']))
        
        # Temps de processament per test
        processing_times = [r.processing_time for r in results]
        if processing_times:
            min_time = min(processing_times)
            max_time = max(processing_times)
            avg_time = sum(processing_times) / len(processing_times)
            
            time_stats = f"""
            <b>Estadístiques de temps de processament:</b><br/>
            • Temps mínim: {min_time:.1f}s<br/>
            • Temps màxim: {max_time:.1f}s<br/>
            • Temps mitjà: {avg_time:.1f}s<br/>
            """
            elements.append(Paragraph(time_stats, self.custom_styles['normal']))
        
        # Distribució d'errors
        elements.extend(self._create_error_matrix(results))
        
        # Recomanacions
        recommendations = self._generate_recommendations(results)
        elements.append(Paragraph("<b>Recomanacions:</b>", self.custom_styles['subheading']))
        elements.append(Paragraph(recommendations, self.custom_styles['normal']))
        
        return elements
    
    def _create_error_matrix(self, results: List[LoginTestResult]) -> List:
        """Crea una taula amb la matriu d'errors, impacte i recomanacions. Retorna sempre una llista."""
        error_distribution: dict[str, int] = {}
        error_definitions = {
            "Temps d'espera esgotat": ("Alt", "Augmentar timeouts, revisar rendiment de l'aplicació."),
            "Error de connexió": ("Crític", "Verificar disponibilitat de les URLs i connectivitat de xarxa."),
            "Selectors no trobats": ("Mitjà", "Revisar les heurístiques de detecció o entrenar la IA amb aquests casos."),
            "Login fallit": ("Alt", "Verificar que les credencials siguin correctes per a l'entorn."),
            "Certificat SSL": ("Alt", "Actualitzar certificats als servidors o configurar bypass si és un entorn de test."),
            "Desconegut": ("Baix", "Analitzar manualment el log per a més detalls.")
        }

        for result in results:
            if result.login_status == "NOK":
                error_type = "Desconegut"
                msg = result.error_message.lower()
                if "timeout" in msg:
                    error_type = "Temps d'espera esgotat"
                elif "connection" in msg or "net::" in msg:
                    error_type = "Error de connexió"
                elif "selector" in msg:
                    error_type = "Selectors no trobats"
                elif "credencials" in msg:
                    error_type = "Login fallit"
                elif "cert" in msg or "ssl" in msg:
                    error_type = "Certificat SSL"
                
                error_distribution[error_type] = error_distribution.get(error_type, 0) + 1

        if not error_distribution:
            return []

        elements = [Paragraph("<b>Matriu d'Errors:</b>", self.custom_styles['subheading'])]
        
        table_data = [['Tipus d\'error', 'Nº de casos', 'Impacte', 'Recomanació']]
        for error_type, count in sorted(error_distribution.items(), key=lambda item: item[1], reverse=True):
            impact, recommendation = error_definitions.get(error_type, ("N/A", "N/A"))
            table_data.append([
                Paragraph(error_type, self.custom_styles['normal']),
                str(count),
                Paragraph(impact, self.custom_styles['normal']),
                Paragraph(recommendation, self.custom_styles['normal'])
            ])

        error_table = Table(table_data, colWidths=[1.2*inch, 0.8*inch, 0.8*inch, 3.7*inch])
        error_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkred),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightyellow]),
        ]))

        elements.append(error_table)
        return elements

    def _generate_recommendations(self, results: List[LoginTestResult]) -> str:
        """Genera recomanacions basades en els resultats"""
        successful = sum(1 for r in results if r.login_status == "OK")
        total = len(results)
        success_rate = (successful / total * 100) if total > 0 else 0
        
        recommendations = ""
        
        if success_rate >= 80:
            recommendations = """
            <b>✅ Recomanacions per mantenir l'èxit:</b><br/>
            • Continuar utilitzant l'automatització per aquestes aplicacions<br/>
            • Mantenir els selectors actuals i actualitzar-los periòdicament<br/>
            • Executar proves regulars per detectar canvis en les interfícies<br/>
            • Considerar augmentar la cobertura de tests per incloure més escenaris
            """
        elif success_rate >= 50:
            recommendations = """
            <b>⚠️ Recomanacions per millorar:</b><br/>
            • Revisar els tests fallits per identificar patrons comuns d'error<br/>
            • Actualitzar els selectors per aplicacions específiques si cal<br/>
            • Considerar configuracions diferents per entorns problemàtics<br/>
            • Implementar timeouts més llargs per aplicacions lentes
            """
        else:
            recommendations = """
            <b>❌ Recomanacions urgents:</b><br/>
            • Revisar immediatament les aplicacions amb errors crítics<br/>
            • Verificar la compatibilitat de l'automatització amb cada aplicació<br/>
            • Considerar desenvolupar selectors personalitzats per casos específics<br/>
            • Implementar solucions de fallback per automatització manual quan sigui necessari
            """
        
        return recommendations

    def _create_quality_gates_section(self, results: List[LoginTestResult]) -> List:
        """Crea la secció de Quality Gates. Retorna sempre una llista."""
        elements = []
        elements.append(Paragraph("Quality Gates", self.custom_styles['heading']))

        # Calcular taxa d'èxit
        # CONSIDEREM OK: 'OK', 'COBERTURA TOTAL', 'COBERTURA PARCIAL'
        ok_status = ["OK", "COBERTURA TOTAL", "COBERTURA PARCIAL"]
        nok_status = ["NOK", "SENSE COBERTURA", "INCONCLUSIU", "FALLIT"]
        
        ok_tests = sum(1 for r in results if r.login_status.upper() in ok_status)
        nok_tests = sum(1 for r in results if r.login_status.upper() in nok_status)
        attempted_tests = ok_tests + nok_tests
        success_rate = (ok_tests / attempted_tests * 100) if attempted_tests > 0 else 0

        # Determinar estat del Quality Gate
        if success_rate >= 90:
            status_text = "PASA"
            status_style = self.custom_styles['gate_pass']
        elif 70 <= success_rate < 90:
            status_text = "AVÍS"
            status_style = self.custom_styles['gate_warn']
        else:
            status_text = "NO PASA"
            status_style = self.custom_styles['gate_fail']

        status_cell = Paragraph(status_text, status_style)

        # Dades de la taula
        gate_data = [
            ['Criteri', 'Valor Obtingut', 'Estat'],
            ['Taxa d\'èxit de login', f"{success_rate:.1f}%", status_cell]
        ]

        gate_table = Table(gate_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch])
        gate_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgrey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
        ]))

        elements.append(gate_table)
        return elements

    def _create_comparison_section(self, current_results: List[LoginTestResult]) -> List[Any]:
        """Crea una secció de comparació. Retorna sempre una llista."""
        elements = []
        elements.append(Paragraph("Evolució Respecte Execució Anterior", self.custom_styles['heading']))

        # Trobar l'últim report d'Excel
        latest_report_path = find_latest_results_excel()

        if not latest_report_path:
            elements.append(Paragraph("No s'ha trobat cap report anterior per a la comparació.", self.custom_styles['normal']))
            return elements

        try:
            # Calcular mètriques actuals
            ok_current = sum(1 for r in current_results if r.login_status == "OK")
            nok_current = sum(1 for r in current_results if r.login_status == "NOK")
            attempted_current = ok_current + nok_current
            rate_current = (ok_current / attempted_current * 100) if attempted_current > 0 else 0
            time_current = sum(r.processing_time for r in current_results) / len(current_results) if current_results else 0

            # Llegir i calcular mètriques anteriors
            df_previous = pd.read_excel(latest_report_path)
            df_previous.columns = [col.strip().lower() for col in df_previous.columns]
            
            required_cols = ['login_status']
            if not all(col in df_previous.columns for col in required_cols):
                raise ValueError("L'Excel anterior no té la columna necessària 'login_status'.")

            # Assegurar que la columna login_status existeix abans de filtrar
            ok_previous = sum(1 for status in df_previous['login_status'].dropna() if status in ["OK", "Correcte"]) if 'login_status' in df_previous.columns else 0
            nok_previous = sum(1 for status in df_previous['login_status'].dropna() if status in ["NOK", "Error"]) if 'login_status' in df_previous.columns else 0

            attempted_previous = ok_previous + nok_previous
            rate_previous = (ok_previous / attempted_previous * 100) if attempted_previous > 0 else 0
            time_previous = df_previous['processing_time'].mean() if 'processing_time' in df_previous.columns and pd.api.types.is_numeric_dtype(df_previous['processing_time']) else 0

            # Calcular diferències
            rate_diff = rate_current - rate_previous
            time_diff = time_current - time_previous

            # Formatar diferències amb colors
            rate_diff_str = f"{'+' if rate_diff >= 0 else ''}{rate_diff:.1f}%"
            time_diff_str = f"{'+' if time_diff >= 0 else ''}{time_diff:.1f}s"
            
            rate_color = colors.green if rate_diff >= 0 else colors.red
            time_color = colors.red if time_diff >= 0 else colors.green  # Millor si el temps baixa

            # Crear taula de comparació
            comparison_data = [
                ['Mètrica', 'Valor Actual', 'Valor Anterior', 'Diferència'],
                ['Taxa d\'èxit', f"{rate_current:.1f}%", f"{rate_previous:.1f}%", Paragraph(rate_diff_str, ParagraphStyle('rate', textColor=rate_color))],
                ['Temps mitjà', f"{time_current:.1f}s", f"{time_previous:.1f}s", Paragraph(time_diff_str, ParagraphStyle('time', textColor=time_color))]
            ]

            comparison_table = Table(comparison_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
            comparison_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.darkgrey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ]))

            elements.append(Paragraph(f"Comparant amb el report: <i>{latest_report_path.name}</i>", self.custom_styles['normal']))
            elements.append(comparison_table)

        except Exception as e:
            logger.error(f"Error comparant amb el report anterior: {e}")
            elements.append(Paragraph(f"No s'ha pogut generar la comparació a causa d'un error: {str(e)}", self.custom_styles['normal']))

        return elements

def _calculate_node_statistics(node_attempts: List[Dict]) -> List[Dict]:
    """
    Calcula estadístiques agregades per node.
    
    Args:
        node_attempts: Llista de dicts amb informació de cada intent
        
    Returns:
        List de dicts amb: node_id, access_count, avg_time_ms, min_time_ms, max_time_ms
    """
    from collections import defaultdict
    
    node_stats = defaultdict(lambda: {'times': [], 'count': 0})
    
    for attempt in node_attempts:
        node_id = attempt.get('node_id', 'unknown')
        time_ms = attempt.get('response_time_ms', 0)
        
        if node_id != 'unknown':
            node_stats[node_id]['times'].append(time_ms)
            node_stats[node_id]['count'] += 1
    
    result = []
    for node_id, stats in node_stats.items():
        times = stats['times']
        if times:
            result.append({
                'node_id': node_id,
                'access_count': stats['count'],
                'avg_time_ms': sum(times) / len(times),
                'min_time_ms': min(times),
                'max_time_ms': max(times)
            })
    
    return sorted(result, key=lambda x: x['access_count'], reverse=True)

def _update_performance_log(results: List[LoginTestResult], settings: Any):
    """
    Crea o actualitza un fitxer CSV amb les mètriques de rendiment.
    Això permet analitzar tendències al llarg del temps.
    """
    log_path = settings.base_dir / "performance_log.csv"
    
    new_data = []
    for r in results:
        entry = {
            "timestamp": generate_timestamp(),
            "test_id": r.test_id,
            "nom_aplicacio": r.nom_aplicacio,
            "environment": settings.environment,
            "login_status": r.login_status,
            "total_duration": r.processing_time,
            "navigation_duration": r.performance.get('navigation_duration'),
            "detection_duration": r.performance.get('detection_duration'),
            "login_duration": r.performance.get('login_duration'),
            "logout_duration": r.performance.get('logout_duration'),
        }
        new_data.append(entry)

    if not new_data:
        return

    df_new = pd.DataFrame(new_data)
    
    try:
        if log_path.exists():
            df_new.to_csv(log_path, mode='a', header=False, index=False, encoding='utf-8')
        else:
            df_new.to_csv(log_path, mode='w', header=True, index=False, encoding='utf-8')
        logger.info(f"Registre de rendiment actualitzat: {log_path}")
    except Exception as e:
        logger.error(f"No s'ha pogut actualitzar el registre de rendiment: {e}")

def generate_metrics_file(results: List[LoginTestResult], settings: Any) -> bool:
    """
    Genera un fitxer JSON amb mètriques agregades per a consum extern.
    """
    if not results:
        return False

    total_tests = len(results)
    ok_tests = sum(1 for r in results if r.login_status == "OK")
    nok_tests = sum(1 for r in results if r.login_status == "NOK")
    skipped_tests = sum(1 for r in results if r.login_status == "SKIPPED")
    attempted_tests = ok_tests + nok_tests
    success_rate = (ok_tests / attempted_tests * 100) if attempted_tests > 0 else 0

    # Reutilitzar lògica de matriu d'errors per al recompte
    error_distribution: dict[str, int] = {}
    for result in results:
        if result.login_status == "NOK":
            error_type = "Desconegut"
            msg = result.error_message.lower()
            if "timeout" in msg: error_type = "Timeout"
            elif "connection" in msg or "net::" in msg: error_type = "Error de connexió"
            elif "selector" in msg: error_type = "Selectors no trobats"
            elif "credencials" in msg: error_type = "Login fallit"
            elif "cert" in msg or "ssl" in msg: error_type = "Certificat SSL"
            error_distribution[error_type] = error_distribution.get(error_type, 0) + 1

    metrics = {
        "last_run_timestamp": generate_timestamp(),
        "environment": settings.environment_display_name,
        "summary": {
            "total_tests": total_tests,
            "ok": ok_tests,
            "nok": nok_tests,
            "skipped": skipped_tests,
            "success_rate_percent": round(success_rate, 2),
        },
        "error_breakdown": error_distribution
    }

    metrics_path = settings.base_dir / "metrics.json"
    try:
        with open(metrics_path, 'w', encoding='utf-8') as f:
            json.dump(metrics, f, indent=2, ensure_ascii=False)
        logger.info(f"Fitxer de mètriques generat: {metrics_path}")
        return True
    except Exception as e:
        logger.error(f"No s'ha pogut generar el fitxer de mètriques: {e}")
        return False

def generate_final_report(results: List[LoginTestResult], run_metadata: Dict[str, Any], generate_pdf: bool = True) -> Dict[str, str]:
    """Genera el report final complet (PDF + Excel)"""
    try:
        timestamp = generate_timestamp()
        report_files = {}
        
        settings = settings_manager.get_settings()
        
        # 1. Generar/Actualitzar Excel
        # Intentar trobar l'Excel existent per aquesta execució (basat en timestamp d'inici)
        start_time_str = run_metadata.get('start_time', '')
        excel_path = None
        
        if start_time_str:
            try:
                # Convertir format "YYYY-MM-DD HH:MM:SS" a "YYYYMMDD_HHMMSS"
                dt = datetime.strptime(start_time_str, "%Y-%m-%d %H:%M:%S")
                ts_str = dt.strftime("%Y%m%d_%H%M%S")
                expected_filename = f"results_{ts_str}.xlsx"
                expected_path = settings.base_dir / expected_filename
                
                if expected_path.exists():
                    excel_path = expected_path
                    logger.info(f"Excel de resultats trobat: {excel_path}")
            except Exception as e:
                logger.warning(f"No s'ha pogut reconstruir el nom del fitxer Excel des del start_time: {e}")

        # Si no el trobem (fallback), el generem de nou (no hauria de passar si s'ha guardat abans)
        # NOTA: Si l'usuari ha desactivat Excel, això no es generarà durant l'execució, 
        # així que aquí tampoc el trobarem. Si volem forçar-ho, hauríem de passar generate_excel també.
        # Per ara assumim que si no existeix, és perquè no s'havia de generar o ha fallat.
        if not excel_path and any(r.login_status != "No provat" for r in results):
             # Només intentem generar fallback si hi ha resultats reals
             pass

        if excel_path:
            report_files['excel'] = str(excel_path)

        # 2. Generar PDF
        if generate_pdf:
            # Utilitzar el MATEIX timestamp que l'Excel per garantir coherència
            if excel_path:
                # Extreure timestamp del nom de l'Excel: results_YYYYMMDD_HHMMSS.xlsx
                match = re.search(r"results_(\d{8}_\d{6})\.xlsx", excel_path.name)
                if match:
                    timestamp = match.group(1)
                else:
                    timestamp = generate_timestamp()
            else:
                timestamp = generate_timestamp()

            pdf_filename = f"test_report_{timestamp}.pdf"
            pdf_path = settings.reports_dir / pdf_filename
            
            # Assegurar que el directori de reports existeix
            settings.reports_dir.mkdir(parents=True, exist_ok=True)
            
            pdf_generator = PDFReportGenerator()
            pdf_generator.generate_report(results, pdf_path, run_metadata)
            
            report_files['pdf'] = str(pdf_path)
        else:
            logger.info("Generació de PDF desactivada per configuració.")

        # 3. Actualitzar log de rendiment
        _update_performance_log(results, settings)

        # 4. Generar fitxer de mètriques
        generate_metrics_file(results, settings)
        
        # 5. Enviar notificacions si estan activades
        notification_manager = NotificationManager()
        notification_manager.send_notification(results, report_files, run_metadata)

        logger.info(f"Report final generat: {report_files}")
        return report_files
        
    except Exception as e:
        logger.error(f"Error generant report final: {e}")
        return {}
