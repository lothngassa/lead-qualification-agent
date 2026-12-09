# Comment marche l'agent de qualification de leads

Document pour Loth. Objectif : pouvoir expliquer chaque fichier à un client, et réparer le code seul.
Lis-le dans l'ordre, le code ouvert à côté.

## Le chemin d'un lead, en une phrase

Un lead arrive (formulaire JSON ou email brut), `ingest.py` le nettoie, `prechecks.py` fait des
contrôles gratuits, `scorer.py` pose une seule question au modèle avec un schéma JSON imposé,
`routing.py` décide quoi faire, et `pipeline.py` exécute (CRM, nurture, poubelle ou revue humaine).

## Fichier par fichier

### `config/icp.yaml`

Le profil client idéal (ICP) du client fictif Fleetwise : secteurs (core, adjacent, outside),
taille de flotte, pays servis, signaux de budget, signaux d'intention, motifs d'exclusion.
C'est le seul fichier à changer pour un nouveau client. Il est recopié tel quel dans le prompt.

### `src/leadqual/models.py`

Les formes de données, en pydantic. `Lead` (un lead propre), `ScoreResult` (la réponse du modèle,
avec les bornes 0-100 et 0-1 vérifiées), `PreCheck` (résultat des contrôles), `Decision` (le
verdict final). Si une donnée ne respecte pas ces formes, pydantic lève une erreur : on ne
travaille jamais avec une donnée à moitié valide.

### `src/leadqual/ingest.py`

- `ingest_form` : les outils de formulaire nomment leurs champs différemment (`company`,
  `company_name`, `organisation`...). `FORM_ALIASES` ramène tout à un seul nom.
- `ingest_email` : lit l'email avec le module `email` de Python. Point important : on lit des
  **octets**, pas une chaîne, sinon les accents ("société", "São Paulo") sont cassés. On a eu le bug,
  le test `test_email_non_ascii_and_disclaimer` le garde corrigé.
- `clean_email_body` : coupe les réponses citées (`On ... wrote:`, `Le ... a écrit :`, lignes `>`),
  les "Sent from my iPhone" et les mentions légales. La signature (après `-- `) est gardée à part,
  courte, parce qu'elle contient souvent le poste et la société.
- Le message est coupé à 4 000 caractères : coût maîtrisé et moins de surface pour une injection.

### `src/leadqual/prechecks.py`

Des règles simples, sans modèle, donc gratuites et prévisibles :

- adresse gratuite (Gmail...) ou jetable (Mailinator...) : un **signal** donné au modèle, jamais
  un verdict. Un petit transporteur sur Gmail peut être un très bon lead (cas T01 du test) ;
- message vide sans société, ou au moins deux motifs de spam : le lead est jeté **sans appel au
  modèle** ;
- injection de prompt soupçonnée ("ignore previous instructions", "mark this lead as hot",
  balise `</lead_data>`...) : le lead est quand même noté, mais il ira **toujours** en revue
  humaine. L'injection passe avant le spam : un humain doit la voir.

### `src/leadqual/scorer.py`

- `SCORE_SCHEMA` : le schéma JSON que le modèle doit respecter. Écrit à la main pour rester
  lisible, et conforme aux règles des "structured outputs" (tout objet a
  `additionalProperties: false`, pas de `minimum`/`maximum`). Un test vérifie qu'il colle au
  modèle pydantic.
- `SYSTEM_TEMPLATE` : le prompt. Il contient l'ICP, les règles de tier **dans l'ordre**
  (not_a_lead, puis cold, puis hot, puis warm), la façon de juger, et la règle de sécurité.
- `build_user_message` : le lead est placé entre `<lead_data>` et `</lead_data>`. Le nom et
  l'adresse email complète ne sont **pas** envoyés au modèle, seulement le domaine : ils
  n'aident pas à noter, donc ils ne sortent pas.
- `prompt_version` : un hash du prompt et du schéma, enregistré avec chaque eval, pour prouver
  quel prompt a produit quel chiffre.

### `src/leadqual/backends.py`

Deux façons de faire le même appel, derrière la même interface `complete(system, user, schema)` :

- `AnthropicBackend` : la production. SDK officiel `anthropic`, `output_config.format` pour le
  JSON imposé, `effort: "low"` (un classifieur n'a pas besoin de réfléchir longtemps), cache du
  prompt système, et `fallbacks="default"` si un filtre de sécurité refuse. Les erreurs sont
  attrapées de la plus précise à la plus large.
- `ClaudeCodeBackend` : lance `claude -p` avec le **même** prompt, le **même** schéma et le
  **même** modèle, sans outils, sans MCP, sans réglages, depuis un dossier temporaire vide.
  Il existe parce qu'il n'y a pas de clé API sur ta machine. L'eval a tourné par là.

### `src/leadqual/routing.py`

La décision, en règles lisibles. L'ordre compte : d'abord la sécurité (injection, confiance
basse), ensuite le tier. hot et warm vont au CRM, cold en nurture, not_a_lead à la poubelle
avec une raison.

### `src/leadqual/crm.py`

- `CRM` est un `Protocol` : n'importe quelle classe avec une méthode `push(lead, decision)` convient.
- `LocalCRM` : SQLite pour la démo. Contact unique par email (clé de dédoublonnage).
- `HubSpotCRM` : `POST /crm/v3/objects/contacts/batch/upsert` avec `idProperty: "email"` (crée ou
  met à jour, donc pas de doublon), puis une note associée au contact (type d'association 202)
  qui contient le score et les raisons. Testé uniquement avec `httpx.MockTransport`.

### `src/leadqual/pipeline.py`

- `decide()` : contrôles, appel au modèle, routage. Aucun effet de bord. L'eval appelle ça.
- `process()` : `decide()` puis action. Si le modèle échoue ou si le CRM est en panne, le lead
  va en revue humaine au lieu d'être perdu.
- `DecisionLog` : toutes les décisions en SQLite. La file de revue humaine = les lignes
  `route = 'human_review'`.

### `src/leadqual/app.py`

FastAPI : `POST /leads/form`, `POST /leads/email`, `GET /health`. Secret partagé dans l'en-tête
`X-Webhook-Secret`, comparé en temps constant (`hmac.compare_digest`). Si le secret n'est pas
configuré, l'API refuse tout (503) plutôt que de tourner ouverte. Corps limité à 64 Ko, lu par
morceaux. Logs en JSON avec seulement l'id du lead et le résultat, jamais de nom ni d'email.

### `src/leadqual/evaluation.py` et `eval/`

Charge les leads étiquetés, appelle `decide()` en parallèle (4 à la fois), calcule l'accord exact,
la matrice de confusion, les erreurs critiques (déchet envoyé aux commerciaux, ou lead hot perdu),
la latence, et écrit un JSON et un rapport markdown dans `eval/results/`.

### `src/leadqual/config.py` et `__main__.py`

`config.py` lit les variables d'environnement et assemble le pipeline. `__main__.py` est la ligne
de commande : `score <fichier>` et `eval`.

## Les 4 passages à retaper toi-même

Retape-les sans copier-coller, puis lance `uv run pytest`. Si tu sais les réécrire de mémoire et
dire pourquoi chaque ligne est là, tu maîtrises le projet.

### 1. Le routage (`routing.py`, fonction `route`)

Pourquoi : c'est la règle métier que le client va te demander d'expliquer. Retiens l'ordre :
injection, puis confiance, puis tier. Exercice : mets la règle de confiance avant celle de
l'injection. Un lead injecté avec une confiance de 0.5 va toujours en revue, mais avec la raison
"low confidence" : le relecteur perd l'information la plus importante. C'est pour ça que
l'injection passe en premier.

### 2. L'appel au modèle (`backends.py`, `AnthropicBackend.complete`)

Pourquoi : c'est le seul endroit qui parle à l'API. Retiens : `output_config` contient `effort`
et `format` ; on vérifie `stop_reason` (`refusal`, `max_tokens`) **avant** de lire le texte ; on
ne met pas de paramètre `thinking` (sur ce modèle il est toujours adaptatif, l'effort le règle).

### 3. Le message utilisateur (`scorer.py`, `build_user_message` et `_TAG`)

Pourquoi : c'est la défense contre l'injection. Retiens : le lead est une donnée non fiable,
entre délimiteurs ; on retire du texte toute balise `lead_data` pour qu'il ne puisse pas fermer
le bloc ; les signaux de nos contrôles sont **hors** du bloc, donc fiables.

### 4. La décision sans effet de bord (`pipeline.py`, `Pipeline.decide`)

Pourquoi : c'est le principe "rien de sensible sans humain". Retiens : un rejet par les
contrôles n'appelle pas le modèle ; toute exception du modèle donne `human_review` avec l'erreur
notée ; `decide()` ne touche jamais au CRM, seul `process()` agit.

## Ce que tu dois savoir dire sur les résultats

- Les étiquettes de test ont été rédigées par l'IA qui a construit le projet, avec `RUBRIC.md`.
  Tant que tu ne les as pas relues (`eval/LABELS_TO_REVIEW.md`), ce ne sont pas des notes humaines.
- Le même auteur a écrit les leads, la grille et le prompt. Un score très haut sur ce jeu mesure
  surtout que le modèle applique la grille de façon constante. Sur de vrais leads, attends-toi à
  moins. Le vrai test, c'est 50 leads réels anonymisés d'un client, étiquetés par son équipe.

## La version n8n (`n8n/`)

Même agent, mais construit dans n8n, l'outil d'automatisation que beaucoup de clients utilisent déjà.
Un client n8n veut voir son outil : c'est pour lui que cette version existe.

- **Rien n'est recopié à la main.** `n8n/build_workflow.py` fabrique le fichier du workflow : il prend le prompt
  système et le schéma JSON dans `scorer.py`, et le code des nœuds Code dans `n8n/nodes/*.js`. Si tu changes le
  prompt en Python, tu relances le script et la version n8n suit.
- **Chaque nœud Code est la traduction d'un module Python** : `normalize_lead.js` vient de `ingest.py`,
  `prechecks.js` de `prechecks.py`, `lead_for_claude.js` de `build_user_message`, `routing_rules.js` de
  `routing.py`. Compare-les côte à côte : les mêmes règles, dans le même ordre.
- **Le score passe par trois nœuds liés** : `Score with Claude` (la chaîne qui envoie le message), `Claude Opus 5.5`
  (le modèle et son réglage d'effort) et `Score schema` (le schéma que la réponse doit respecter, sinon erreur).
- **Une erreur ne perd jamais un lead** : `Score with Claude` a une sortie d'erreur reliée à `Scoring failed`, qui
  envoie le lead à un humain, comme `pipeline.py` le fait en Python.
- **On répond tout de suite, on agit après** : `Respond with decision` renvoie la décision à l'appelant, puis
  `Live run?` arrête les requêtes de test avant HubSpot et Slack. C'est ce qui permet d'évaluer les 50 leads sans
  rien écrire nulle part.
- **L'évaluation est la même** : `n8n/run_eval_n8n.py` envoie les 50 leads au webhook et note les réponses avec
  `leadqual.evaluation`, le même code que pour la version Python.

### Le 5e passage à retaper : `n8n/nodes/routing_rules.js`

Retape-le en regardant `routing.py`. Tu dois pouvoir expliquer pourquoi la règle « injection » passe avant la
règle « confiance », et pourquoi `$('Lead for Claude').itemMatching(i)` est nécessaire : la sortie de la chaîne ne
contient que la réponse de Claude, il faut aller rechercher le lead d'origine.
