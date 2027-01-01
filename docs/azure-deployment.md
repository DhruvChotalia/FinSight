# Azure Container Apps deployment: test record

On January 1, 2027 the FinSight MCP server ran on Azure Container Apps (Canada Central, Azure for Students), reading from a Neo4j Aura Free database. It is not kept online between demos.

![Azure portal showing the app running, with the subscription ID and address covered](screenshots/azure-container-app.png)

- Images: built, tested and published by the [container-apps workflow](../.github/workflows/container-apps.yml) from commit `663819f`
- Infrastructure: [containerapp-env.bicep](../infra/container-apps/containerapp-env.bicep) and [mcp-server.bicep](../infra/container-apps/mcp-server.bicep)
- Recreate it: [deploy.sh](../infra/container-apps/deploy.sh)
- Cold start: after 10 idle minutes, the first answer took 25.3 seconds and every tool then worked on its first call

## What was created

The resource group held only the environment and the app:

![Resource group with the Container Apps environment and the app, both in Canada Central](screenshots/azure-resources.png)

Both Bicep files deployed successfully:

![Deployment history showing mcp-server and containerapp-env as Succeeded on January 1, 2027](screenshots/azure-deployments.png)

The app runs four containers that share one address:

![Container list: mcp-server, knowledge-graph, retrieval and llm-engine](screenshots/azure-containers.png)

## Recorded session

Output of an MCP client calling the live server. The app name is hidden and long answers are cut at 900 characters. The AI answers are unedited.

```text
Recorded 2027-01-01 19:01:18 UTC
Host: (app name hidden).canadacentral.azurecontainerapps.io

GET /health -> 200 {"status":"ok"} (0.2s)
POST /mcp/ with no key -> 401
POST /mcp/ with wrong key -> 401
MCP session opened with server 'finsight'
Tools: finsight_risk_profile, finsight_company_connections, finsight_search, finsight_ask, finsight_summarize

--- finsight_risk_profile {'ticker': 'JPM'} | error=False | 0.3s
Company: JPMorgan Chase & Co. (JPM)
Illustrative risk score (demo value, not calculated): 4.41/10
Risk Factors: Credit losses: Q3 2024 provision was $3.1B, up from $1.4B a year earlier, Basel III endgame: JPMorgan said the 2023 proposal would add $50B in required capital, Operational risk: $250M OCC penalty over trade surveillance gaps (March 2024), supply chain risk, macroeconomic risk, operational risk, credit risk, geopolitical risk, climate risk, cybersecurity risk, talent risk, competition risk, artificial intelligence risk, privacy risk, legal risk, regulatory risk, reputational risk, currency risk, interest rate risk, liquidity risk
Regulated by: OCC, Federal Reserve, FDIC, CFTC, SEC
Regulators and rules mentioned in its documents (not necessarily its regulators): Federal Reserve, FDIC, Basel III
Persons: 
Documents: 12

--- finsight_company_connections {'ticker': 'JPM'} | error=False | 0.3s
Peers of JPM:
  GS: supply chain risk, macroeconomic risk, operational risk
  MSFT: supply chain risk, macroeconomic risk, operational risk
  TSLA: supply chain risk, operational risk, credit risk
  AAPL: supply chain risk, macroeconomic risk, operational risk
  NVDA: supply chain risk, macroeconomic risk, operational risk

--- finsight_search {'query': 'cybersecurity risk', 'ticker': 'JPM', 'top': 2} | error=False | 1.0s
[0] sec-filing | JPM | 2026-02-13T00:00:00+00:00
Any of the above cybersecurity risks to which JPMorganChase may be exposed could also affect JPMorganChase’s vendors or other third parties with which it does business or is interconnected, including governmental entities and other market participants. A successful circumvention of JPMorganChase’s s

[1] sec-filing | JPM | 2026-02-13T00:00:00+00:00
JPMorganChase has experienced security breaches due to cyber attacks in the past, and future breaches are inevitable. Any such breach could result in serious and harmful consequences for JPMorganChase or its clients and customers. JPMorganChase cannot guarantee that it will always detect cybersecuri

--- finsight_ask {'query': 'What does JPMorgan say about cybersecurity risk?', 'ticker': 'JPM'} | error=False | 6.9s
### Key Findings
* **Inevitability and Detection Limits:** JPMorganChase states that past security breaches have occurred, future breaches are inevitable, and the firm cannot guarantee it will always detect cybersecurity threats or implement effective preventive measures [chunk_0].
* **Evolving Threat Landscape:** Cyber attacks feature increasingly sophisticated, frequently evolving techniques (including advanced social engineering via AI and quantum computing) and can originate from well-resourced, sustained threat actors [chunk_0].
* **Third-Party and Interconnectedness Vulnerabilities:** The bank lacks control over the cybersecurity systems of its clients, customers, counterparties, and third-party service vendors, whose slower adoption of protections or compromises can increase JPMorganChase's vulnerability [chunk_0, chunk_1, chunk_3].
* **Potential Consequences:** Successful attacks [cut]

--- finsight_summarize {'ticker': 'JPM'} | error=False | 5.7s
• Legal, Regulatory, and Compliance Risks:** JPMorgan Chase operates in a highly regulated environment subject to extensive supervision, varying cross-jurisdictional implementations, executive branch actions, and potential penalties or resolutions from governmental litigation and investigations [chunk_2]. Employee conduct failures can additionally trigger regulatory enforcement actions, litigation, and severe reputational damage [chunk_4].
• Market, Credit, and Liquidity Pressures:** The firm faces risks from unfavorable economic and market conditions, interest rate and credit spread fluctuations, client credit deterioration, collateral value declines, and potential liquidity impairments driven by funding dependence on subsidiaries or credit rating downgrades [chunk_0, chunk_2].
• Operational, Model, and Risk Management Vulnerabilities:** Significant potential impacts stem from operation [cut]
```
