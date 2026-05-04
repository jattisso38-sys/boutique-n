import flet as ft
import mysql.connector
from datetime import datetime
import os
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A7 

# --- CONFIGURATION DB ---
def get_db():
    try:
        return mysql.connector.connect(
            host="gateway01.eu-central-1.prod.aws.tidbcloud.com",
            user="3hL93X2WWZnPC6h.root",
            password="tX4GxUmGdoY6dA2C", 
            database="gestion_magasin",
            port=4000,
            ssl_ca="ca.pem" 
        )
    except Exception as e:
        print(f"ERREUR DB : {e}")
        return None # Retourne rien si ça échoue

def main(page: ft.Page):
    page.title = "DEUS EST - Système de Gestion"
    page.theme_mode = ft.ThemeMode.DARK
    panier = []

    # --- LOGIQUE PDF ---
    def generer_ticket_pdf(liste_articles, total_vente):
        try:
            nom_fichier = f"ticket_{datetime.now().strftime('%H%M%S')}.pdf"
            c = canvas.Canvas(nom_fichier, pagesize=A7)
            largeur, hauteur = A7
            
            NOM_BOUTIQUE = "DEUS EST"
            ADRESSE = "Attiegou Koklovikope, Lomé, Togo"
            TELEPHONE = "(+228) 99 27 25 00"

            c.setFont("Helvetica-Bold", 12)
            c.drawCentredString(largeur/2, hauteur - 20, NOM_BOUTIQUE)
            c.setFont("Helvetica", 7)
            c.drawCentredString(largeur/2, hauteur - 32, ADRESSE)
            c.drawCentredString(largeur/2, hauteur - 42, f"Tél: {TELEPHONE}")
            c.setFont("Helvetica", 8)
            c.drawCentredString(largeur/2, hauteur - 55, f"Date: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
            c.line(10, hauteur - 65, largeur - 10, hauteur - 65)
            
            y = hauteur - 80
            for art in liste_articles:
                c.drawString(10, y, f"{art['nom'][:18]}")
                c.drawRightString(largeur - 10, y, f"{art['prix']} F")
                y -= 12
            
            c.line(10, y, largeur - 10, y)
            y -= 15
            c.setFont("Helvetica-Bold", 10)
            c.drawString(10, y, "TOTAL:")
            c.drawRightString(largeur - 10, y, f"{total_vente} FCFA")
            
            c.save()
        except Exception as e:
            print(f"Erreur PDF: {e}")

    # --- LOGIQUE SQL ---
    def charger_produits_db(filtre=""):
        try:
            db = get_db(); cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT id, nom, prix, quantite FROM produits WHERE nom LIKE %s", (f"%{filtre}%",))
            res = cursor.fetchall(); db.close()
            return res
        except: return []

    def charger_ventes_db():
        try:
            db = get_db(); cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT id, date_vente, total FROM ventes ORDER BY date_vente DESC")
            res = cursor.fetchall(); db.close()
            return res
        except: return []

    def charger_stats_7_jours():
        try:
            db = get_db(); cursor = db.cursor()
            sql = "SELECT DATE_FORMAT(date_vente, '%d/%m'), SUM(total) FROM ventes WHERE date_vente >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) GROUP BY DATE(date_vente) ORDER BY DATE(date_vente) ASC"
            cursor.execute(sql); res = cursor.fetchall(); db.close()
            return res
        except: return []

    def ajouter_modifier_produit(nom, prix, qte):
        try:
            db = get_db(); cursor = db.cursor()
            sql = "INSERT INTO produits (nom, prix, quantite) VALUES (%s, %s, %s) ON DUPLICATE KEY UPDATE prix=%s, quantite=%s"
            cursor.execute(sql, (nom, prix, qte, prix, qte))
            db.commit(); db.close()
            return True
        except: return False

    def supprimer_produit_db(id_p):
        try:
            db = get_db(); cursor = db.cursor()
            cursor.execute("DELETE FROM produits WHERE id = %s", (id_p,))
            db.commit(); db.close()
            return True
        except: return False

    def enregistrer_vente_db(total, panier):
        db = get_db()
        cursor = db.cursor()
        try:
            cursor.execute("START TRANSACTION")
            cursor.execute("INSERT INTO ventes (total) VALUES (%s)", (total,))
            for art in panier:
                cursor.execute("UPDATE produits SET quantite = quantite - 1 WHERE id = %s AND quantite > 0", (art['id'],))
                if cursor.rowcount == 0: raise Exception(f"Rupture de stock pour {art['nom']}")
            db.commit(); return True
        except Exception as e:
            db.rollback(); print(f"Erreur transaction: {e}"); return False
        finally: db.close()

    # --- VUES ---
    def charger_graphique(e):
        page.clean()
        data = charger_stats_7_jours()
        chart_row = ft.Row(alignment="center", vertical_alignment="end", spacing=20)
        if data:
            # Correction ici : on cible d pour le montant
            max_t = max(float(d) for d in data) if data else 1
            for d_str, t in data:
                h = (float(t) / max_t) * 250 if max_t > 0 else 10
                chart_row.controls.append(ft.Column([ft.Text(f"{int(t)}", size=10), ft.Container(width=40, height=h, bgcolor="blue", border_radius=5), ft.Text(d_str, size=12)], horizontal_alignment="center", alignment="end"))
        page.appbar = ft.AppBar(title=ft.Text("STATISTIQUES 7 JOURS"), actions=[ft.TextButton("RETOUR", on_click=lambda _: charger_admin(None))])
        page.add(ft.Container(content=ft.Column([ft.Text("Recettes journalières", size=20, weight="bold"), ft.Divider(), chart_row], horizontal_alignment="center"), padding=40))
        page.update()

    def charger_historique(e):
        page.clean()
        table = ft.DataTable(columns=[ft.DataColumn(ft.Text("ID")), ft.DataColumn(ft.Text("Date")), ft.DataColumn(ft.Text("Total"))])
        for v in charger_ventes_db():
            table.rows.append(ft.DataRow(cells=[ft.DataCell(ft.Text(str(v['id']))), ft.DataCell(ft.Text(str(v['date_vente']))), ft.DataCell(ft.Text(f"{v['total']:.0f} FCFA"))]))
        page.appbar = ft.AppBar(title=ft.Text("HISTORIQUE"), actions=[ft.TextButton("RETOUR", on_click=lambda _: charger_admin(None))])
        page.add(ft.Column([table], scroll="always", expand=True)); page.update()
# --- PROTECTION ADMIN ---
   # --- PROTECTION ADMIN CORRIGÉE ---
    def demander_mdp(e):
        print("--- Tentative d'ouverture forcée ---")
        field_mdp = ft.TextField(label="Mot de passe", password=True)
        
        dlg = ft.AlertDialog(
            title=ft.Text("ACCÈS RÉSERVÉ"),
            content=field_mdp,
            actions=[
                ft.TextButton("RETOUR", on_click=lambda e: (setattr(dlg, "open", False), page.update())),
                ft.TextButton("ENTRER", on_click=lambda e: verifier_mdp(field_mdp.value, dlg))
            ]
        )
        
        page.dialog = dlg
        dlg.open = True
        page.update() # Rafraîchit l'interface pour afficher la boîte
        print("--- Fin de la fonction demander_mdp ---")

    def verifier_mdp(mdp, dlg):
        if mdp == "1234":
            page.close(dlg)
            charger_admin(None)
        else:
            page.snack_bar = ft.SnackBar(ft.Text("Mot de passe incorrect !"), bgcolor="red")
            page.snack_bar.open = True
            page.update()
          
    def charger_admin(e):
        db = get_db()
        if db is None:
            page.add(ft.Text("ERREUR : Impossible de se connecter à la base !"))
            page.update()
            return 
        
        page.clean()
        input_nom = ft.TextField(label="Nom Produit", expand=True)
        input_prix = ft.TextField(label="Prix", width=120)
        input_qte = ft.TextField(label="Stock", width=120)
        table = ft.DataTable(columns=[ft.DataColumn(ft.Text("Nom")), ft.DataColumn(ft.Text("Prix")), ft.DataColumn(ft.Text("Stock")), ft.DataColumn(ft.Text("Action"))])
        
        def rafraichir():
            table.rows.clear()
            for p in charger_produits_db():
                color = "white"
                if p['quantite'] == 0: color = "red"
                elif p['quantite'] < 5: color = "orange"
                table.rows.append(ft.DataRow(cells=[
                    ft.DataCell(ft.Text(p['nom'])),
                    ft.DataCell(ft.Text(str(p['prix']))),
                    ft.DataCell(ft.Text(str(p['quantite']), color=color, weight="bold")),
                    ft.DataCell(ft.TextButton("SUPPRIMER", on_click=lambda _, id_p=p['id']: (supprimer_produit_db(id_p), rafraichir())))
                ]))
            page.update()
            
        page.appbar = ft.AppBar(title=ft.Text("ADMINISTRATION"), bgcolor="bluegrey", actions=[
            ft.TextButton("STATS", on_click=charger_graphique),
            ft.TextButton("HISTO", on_click=charger_historique),
            ft.TextButton("QUITTER", on_click=lambda _: vue_accueil())
        ])
        page.add(ft.Row([input_nom, input_prix, input_qte, ft.FilledButton("AJOUTER", on_click=lambda _: (ajouter_modifier_produit(input_nom.value, input_prix.value, input_qte.value), rafraichir()))]), ft.Divider(), ft.Column([table], scroll="always", expand=True))
        rafraichir()

    def charger_boutique(e):
        page.clean()
        stock_list = ft.Column(scroll="always", expand=True)
        panier_list = ft.Column(scroll="always", expand=True)
        total_txt = ft.Text("Total: 0 FCFA", size=25, color="green", weight="bold")
        search_field = ft.TextField(label="Chercher...", on_change=lambda e: rafraichir_rayons(e.control.value))
        
        def rafraichir_rayons(filtre=""):
            stock_list.controls.clear()
            for p in charger_produits_db(filtre):
                btn_label = "AJOUTER"
                btn_color = "blue"
                if p['quantite'] <= 0: btn_label = "ÉPUISÉ"; btn_color = "red"
                stock_list.controls.append(ft.ListTile(title=ft.Text(p['nom'].upper(), weight="bold"), subtitle=ft.Text(f"{p['prix']} FCFA | Dispo: {p['quantite']}"), 
                    trailing=ft.FilledButton(btn_label, bgcolor=btn_color, on_click=lambda _, prod=p: ajouter_au_panier(prod))))
            page.update()
        
        def rafraichir_panier():
            panier_list.controls.clear()
            for i, art in enumerate(panier):
                panier_list.controls.append(ft.Container(content=ft.Row([ft.Text(art['nom'], expand=True), ft.Text(f"{art['prix']} F"), 
                    ft.TextButton(content=ft.Text("X", color="red", weight="bold"), on_click=lambda _, idx=i: supprimer_du_panier(idx))]), padding=5))
            total_txt.value = f"Total: {sum(item['prix'] for item in panier):,.0f} FCFA"; page.update()
        
        def ajouter_au_panier(p):
            panier.append(p.copy()); rafraichir_panier()
            
        def supprimer_du_panier(index):
            panier.pop(index); rafraichir_panier()
            
        def valider_vente(e):
            if panier:
                total_v = sum(item['prix'] for item in panier)
                if enregistrer_vente_db(total_v, panier):
                    generer_ticket_pdf(panier, total_v)
                    panier.clear(); rafraichir_panier(); rafraichir_rayons(); page.snack_bar = ft.SnackBar(ft.Text("Vente validée !"), bgcolor="green"); page.snack_bar.open = True; page.update()
                else:
                    page.snack_bar = ft.SnackBar(ft.Text("Erreur: Stock insuffisant !"), bgcolor="red"); page.snack_bar.open = True; page.update()
        
        page.appbar = ft.AppBar(title=ft.Text("CAISSE"), bgcolor="blue", actions=[ft.TextButton("FERMER", on_click=lambda _: (panier.clear(), vue_accueil()))])
        page.add(ft.Row([ft.Column([search_field, stock_list], expand=2), ft.VerticalDivider(),
            ft.Column([ft.Text("PANIER"), ft.Container(content=panier_list, expand=True, bgcolor="#1a1c1e", border_radius=10), total_txt, 
                       ft.FilledButton("VALIDER LA VENTE", bgcolor="green", width=300, on_click=valider_vente),
                       ft.TextButton("VIDER LE PANIER", on_click=lambda _: (panier.clear(), rafraichir_panier()))], expand=1)], expand=True))
        rafraichir_rayons()

       def vue_accueil():
        page.clean()
        page.vertical_alignment = "start"
        page.horizontal_alignment = "stretch"
        
        list_prod = ft.ListView(expand=True, spacing=10)
        col_panier = ft.Column(scroll="always")
        txt_total = ft.Text("TOTAL: 0 FCFA", size=20, weight="bold")
        
        # --- LOGIQUE DE RECHERCHE ---
        def filtrer_produits(e):
            critere = search_field.value.lower()
            list_prod.controls.clear()
            for p in charger_produits_db():
                if critere in p['nom'].lower():
                    list_prod.controls.append(
                        ft.ListTile(
                            title=ft.Text(p['nom']),
                            subtitle=ft.Text(f"{p['prix']} F | Stock: {p['quantite']}"),
                            trailing=ft.ElevatedButton("Ajouter", on_click=lambda _, prod=p: ajouter_au_panier(prod))
                        )
                    )
            page.update()

        def ajouter_au_panier(p):
            panier.append(p)
            rafraichir_panier()
            page.snack_bar = ft.SnackBar(ft.Text(f"{p['nom']} ajouté !"), duration=1000)
            page.snack_bar.open = True
            page.update()

        # Barre de recherche (l'élément visuel)
        search_field = ft.TextField(
            label="Rechercher un produit...",
            prefix_icon=ft.icons.SEARCH,
            on_change=filtrer_produits, # Se déclenche à chaque lettre tapée
            expand=True
        )

        def rafraichir_panier():
            col_panier.controls.clear()
            total = sum(float(p['prix']) for p in panier)
            for i, item in enumerate(panier):
                col_panier.controls.append(ft.ListTile(
                    title=ft.Text(item['nom']), 
                    subtitle=ft.Text(f"{item['prix']} F"),
                    trailing=ft.IconButton(ft.icons.DELETE_OUTLINE, on_click=lambda _, idx=i: retirer(idx))
                ))
            txt_total.value = f"TOTAL: {total} FCFA"
            page.update()

        def retirer(idx):
            panier.pop(idx)
            rafraichir_panier()

        def encaisser(e):
            if not panier: return
            total = sum(float(p['prix']) for p in panier)
            if enregistrer_vente_db(total):
                generer_ticket_pdf(panier, total)
                panier.clear()
                vue_accueil()

        # Premier chargement de la liste
        filtrer_produits(None)

        page.appbar = ft.AppBar(
            title=ft.Text("DEUS EST - VENTE"), 
            actions=[ft.IconButton(ft.icons.PERSON, on_click=vue_login_admin)]
        )
        
        page.add(
            ft.Row([search_field]), # On place la barre de recherche tout en haut
            ft.Row([
                ft.Container(content=list_prod, expand=2),
                ft.VerticalDivider(),
                ft.Container(content=ft.Column([
                    ft.Text("PANIER", size=20, weight="bold"), 
                    col_panier, 
                    txt_total, 
                    ft.FilledButton("ENCAISSER", on_click=encaisser, width=300)
                ]), expand=1)
            ], expand=True)
        )
        page.update()


    vue_accueil()
# C'est cette ligne qui permet de transformer en appli sans erreur
ft.app(target=main, view=ft.AppView.FLET_APP)
