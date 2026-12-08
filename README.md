# MAC-SQL-SR — Selective Repair

Artefatos computacionais da avaliação exploratória de reparo seletivo em agentes Text-to-SQL. O pacote permite recontar os resultados da D3 natural e do lote de decisão e recalcular a pontuação da V6 sintética.

## Verificação offline

Clone ou baixe o repositório. Na pasta do projeto, execute com Python 3.9 ou posterior.

    python scripts/reproduzir.py

O comando usa a biblioteca padrão do Python, incluindo SQLite. A verificação dispensa Docker, Gemini, credenciais e a instalação de bancos do BIRD. A saída é um JSON com os desfechos recalculados. Uma divergência de integridade ou pontuação encerra a execução com erro.

| Conjunto | Resultados verificáveis |
| --- | --- |
| D3 natural | Acurácia de execução de 25/32 por braço, recuperações, regressões, localização, preservação por requisito no caso avaliado e custo lógico. |
| V6 sintética | Recuperação de 1/8 no reparo genérico e 3/8 no seletivo. Os dois braços preservaram a saída dos oito controles. |
| Lote natural final | Quatro questões com falha demonstrada, 14 controles julgáveis e seis casos indeterminados. O lote ficou abaixo do mínimo de oito questões com falha. |

## Dados e alcance

- [Indicadores naturais](data/natural.json) contém os valores por caso e por artefato usados nas recontagens e os hashes dos arquivos de origem arquivados. O pacote exclui perguntas, consultas e resultados naturais, bancos do BIRD, comentários dos avaliadores e identificadores originais.
- O [ensaio V6](data/v6) inclui o banco fictício, os casos sintéticos, a referência, o registro selado e a pontuação arquivada. O [avaliador](scripts/score_v6.py) verifica o selo e executa as consultas arquivadas em modo somente leitura sobre o banco fictício. O [manifesto de integridade](data/sha256.json) cobre os arquivos de evidência distribuídos.
- Na D3, a recontagem usa os indicadores arquivados. A reexecução SQL se aplica à V6. A geração de candidatos pelo Gemini e a avaliação humana exigem condições e insumos próprios. A reserva confirmatória permaneceu fechada.
- Os estados sintéticos foram usados no desenvolvimento do mecanismo até a V6. O placar documenta a viabilidade nessas condições. A eficácia comparativa em novos casos permanece em aberto.
