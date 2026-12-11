# Checklist de divendres (Max)

Termini: divendres 11/12 a les 18:00 PST = dissabte 12/12 a les 03:00 a Barcelona. Objectiu: enviar abans de les 23:00.

## Ara mateix

1. **Codi a GitHub.** Ja és a la branca `claude/new-session-pdgz2k` amb la PR "Friday: React app on Vercel (Claude)". Revisa-la i fes merge a `main` (o demana-ho a Codex).
2. **Comprova l'app en una finestra privada:** https://actpath-eu.vercel.app/?mode=judge (ha de carregar sense login).
3. Obre https://actpath-api.vercel.app/api/health (ha de dir `"ok":true`).

## Vídeo (màxim 2:00)

4. Segueix `submission/VIDEO_PLAN.md` (1:50, frases ja escrites).
5. Abans de gravar, obre l'app un cop i espera 5 segons (escalfa l'API).
6. Puja'l a YouTube com a públic o no llistat.

## Devpost

7. Enganxa el text de `submission/DEVPOST_FINAL.md` (seccions en ordre).
8. "Try it out": https://actpath-eu.vercel.app/?mode=judge
9. Imatges: les de `submission/screenshots/web-*.png` (vegeu `submission/GALLERY.md`), miniatura 3:2.
10. Vídeo: l'enllaç de YouTube.
11. Formulari: elevator pitch, Built with, Relate mode = Single file, store path `data/ai_act.rl`, frase "why this mode" (tot a DEVPOST_FINAL.md).
12. **Submit** abans de les 23:00.

## GitHub

13. About del repo: descripció "Is your AI legal in the EU? Every answer is a checkable path in one embedded Relate graph." i website https://actpath-eu.vercel.app
14. Mantén el topic `relate` (afegeix també `eu-ai-act`, `cypher`, `graph`).

## Comprovació final (18 punts)

- [ ] L'app obre sense login en finestra privada
- [ ] La landing mostra 30/30, 808/808, 9/10
- [ ] El xip "Recruitment screening" dona High-risk
- [ ] Viatge en el temps: avui 1 de 8, 2 Dec 2027 → 8 de 8
- [ ] "Re-check this path in the graph" obre el camí i el Cypher
- [ ] "Exact wording" mostra l'article 26(2)
- [ ] CV formatting tool: Not high-risk → High-risk en activar "It profiles people"
- [ ] Mode "Under the hood" mostra consultes, SHA-256 i capes
- [ ] Explore: cerca "human oversight" i obre l'article 14
- [ ] Explore: les preguntes preparades ("Ready-made questions") s'executen totes
- [ ] Explore → "Relate in your browser": carrega i diu 863/863 idèntiques
- [ ] "What we understood" ressalta les teves pròpies frases
- [ ] Una descripció innòcua ("spam filter for our inbox") diu "You're talking about email spam filtering"
- [ ] El mòbil (390 px) es veu bé
- [ ] README amb el badge verd i l'enllaç en directe
- [ ] El vídeo dura menys de 2:00 i és públic
- [ ] Tots els números del text de Devpost coincideixen amb els fitxers
- [ ] Submit fet abans de les 23:00
