#include "../back/dfs/dfs.h"
#include "../back/grafo/grafo.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

static int existe_aresta(const Grafo *g, int u, int v) {
    NoAresta *atual = g->vertices[u].lista_adj;
    while (atual) {
        if (atual->id_destino == v) {
            return 1;
        }
        atual = atual->prox;
    }
    return 0;
}

static void validar_ordem_topologica(const Grafo *g, const ResultadoDFS *res, int id_alvo) {
    assert(res != NULL);
    assert(res->tem_ciclo == 0);
    assert(res->ciclo == NULL);
    assert(res->tamanho_ciclo == 0);
    assert(res->tamanho_ordem >= 1);
    assert(res->ordem_instalacao[res->tamanho_ordem - 1] == id_alvo);

    int *pos = (int *)malloc((size_t)g->num_vertices * sizeof(int));
    assert(pos != NULL);
    for (int i = 0; i < g->num_vertices; i++) {
        pos[i] = -1;
    }

    for (int i = 0; i < res->tamanho_ordem; i++) {
        int id = res->ordem_instalacao[i];
        assert(id >= 0 && id < g->num_vertices);
        assert(pos[id] == -1); /* sem duplicatas */
        pos[id] = i;
    }

    for (int i = 0; i < res->tamanho_ordem; i++) {
        int u = res->ordem_instalacao[i];
        NoAresta *a = g->vertices[u].lista_adj;
        while (a) {
            int v = a->id_destino;
            assert(pos[v] != -1);
            assert(pos[v] < pos[u]);
            a = a->prox;
        }
    }

    free(pos);
}

static void validar_ciclo(const Grafo *g, const ResultadoDFS *res) {
    assert(res != NULL);
    assert(res->tem_ciclo == 1);
    assert(res->ordem_instalacao == NULL);
    assert(res->tamanho_ordem == 0);
    assert(res->ciclo != NULL);
    assert(res->tamanho_ciclo >= 2);
    assert(res->ciclo[0] == res->ciclo[res->tamanho_ciclo - 1]);

    for (int i = 0; i < res->tamanho_ciclo - 1; i++) {
        assert(existe_aresta(g, res->ciclo[i], res->ciclo[i + 1]));
    }
}

static void testar_dag_manual(void) {
    /* Diamante: 0 -> 1, 0 -> 2, 1 -> 3, 2 -> 3, 3 -> 4; 5 isolado */
    Grafo *g = grafo_criar(6);
    assert(g != NULL);
    grafo_adicionar_aresta(g, 0, 1);
    grafo_adicionar_aresta(g, 0, 2);
    grafo_adicionar_aresta(g, 1, 3);
    grafo_adicionar_aresta(g, 2, 3);
    grafo_adicionar_aresta(g, 3, 4);

    ResultadoDFS *res = dfs_analisar_pacote(g, 0);
    validar_ordem_topologica(g, res, 0);
    assert(res->tamanho_ordem == 5);
    assert(res->ordem_instalacao[0] == 4);
    assert(res->ordem_instalacao[4] == 0);
    dfs_liberar_resultado(res);

    ResultadoDFS *isolado = dfs_analisar_pacote(g, 5);
    validar_ordem_topologica(g, isolado, 5);
    assert(isolado->tamanho_ordem == 1);
    assert(isolado->ordem_instalacao[0] == 5);
    dfs_liberar_resultado(isolado);

    assert(dfs_analisar_pacote(NULL, 0) == NULL);
    assert(dfs_analisar_pacote(g, -1) == NULL);
    assert(dfs_analisar_pacote(g, 6) == NULL);

    grafo_liberar(g);
    printf("[OK] Teste manual de DAG e Ordenacao Topologica\n");
}

static void testar_ciclo_manual(void) {
    Grafo *g1 = grafo_criar(3);
    assert(g1 != NULL);
    grafo_adicionar_aresta(g1, 0, 1);
    grafo_adicionar_aresta(g1, 1, 2);
    grafo_adicionar_aresta(g1, 2, 0);

    ResultadoDFS *r1 = dfs_analisar_pacote(g1, 0);
    validar_ciclo(g1, r1);
    assert(r1->tamanho_ciclo == 4);
    dfs_liberar_resultado(r1);
    grafo_liberar(g1);

    Grafo *g2 = grafo_criar(5);
    assert(g2 != NULL);
    grafo_adicionar_aresta(g2, 0, 4);
    grafo_adicionar_aresta(g2, 0, 1);
    grafo_adicionar_aresta(g2, 1, 2);
    grafo_adicionar_aresta(g2, 2, 3);
    grafo_adicionar_aresta(g2, 3, 1);

    ResultadoDFS *r2 = dfs_analisar_pacote(g2, 0);
    validar_ciclo(g2, r2);
    assert(r2->tamanho_ciclo == 4);
    for (int i = 0; i < r2->tamanho_ciclo; i++) {
        assert(r2->ciclo[i] != 0);
        assert(r2->ciclo[i] != 4);
    }
    dfs_liberar_resultado(r2);
    grafo_liberar(g2);

    printf("[OK] Teste manual de deteccao e reconstrucao de ciclos\n");
}

static void testar_csv_real(void) {
    Grafo *g = carregar_grafo_csv("dados/pacotes.csv", "dados/dependencias.csv");
    assert(g != NULL);

    const char *alvos[] = {"tzdata", "zlib1g", "curl", "nginx"};
    int total_alvos = (int)(sizeof(alvos) / sizeof(alvos[0]));
    int encontrou_dag = 0;

    for (int i = 0; i < total_alvos; i++) {
        int id = grafo_buscar_id_por_nome(g, alvos[i]);
        assert(id >= 0);

        ResultadoDFS *res = dfs_analisar_pacote(g, id);
        assert(res != NULL);

        if (res->tem_ciclo) {
            validar_ciclo(g, res);
            printf("[INFO] CSV real (%s): ciclo detectado com %d nos (", alvos[i], res->tamanho_ciclo);
            for (int j = 0; j < res->tamanho_ciclo; j++) {
                printf("%s%s", g->vertices[res->ciclo[j]].nome,
                       (j + 1 < res->tamanho_ciclo) ? " -> " : "");
            }
            printf(")\n");
        } else {
            validar_ordem_topologica(g, res, id);
            encontrou_dag = 1;
            printf("[OK] CSV real (%s): ordem topologica valida com %d pacotes\n",
                   alvos[i], res->tamanho_ordem);
        }

        dfs_liberar_resultado(res);
    }

    assert(encontrou_dag == 1);
    grafo_liberar(g);
}

int main(void) {
    testar_dag_manual();
    testar_ciclo_manual();
    testar_csv_real();
    return 0;
}
