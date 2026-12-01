#ifndef DFS_H
#define DFS_H

#include "../grafo/grafo.h"

typedef enum CorDFS {
    DFS_BRANCO = 0,
    DFS_CINZA = 1,
    DFS_PRETO = 2
} CorDFS;

typedef struct ResultadoDFS {
    int tem_ciclo;
    int *ordem_instalacao;
    int tamanho_ordem;
    int *ciclo;
    int tamanho_ciclo;
} ResultadoDFS;

ResultadoDFS* dfs_analisar_pacote(const Grafo *g, int id_alvo);
void dfs_liberar_resultado(ResultadoDFS *res);

#endif
