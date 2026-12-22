import json
import os
import re
import shutil
import urllib.request
import zipfile

VERSAO_ATUAL = "1.1.0"

# Troque pelos links "Raw" do seu repositório no GitHub
URL_VERSAO = (
    "https://githubusercontent.com"
)
URL_SCRIPT = (
    "https://githubusercontent.com"
)


def versao_tupla(texto):
    return tuple(int(p) for p in re.findall(r"\d+", str(texto)))


def verificar_atualizacao():
    if "SEU_USUARIO" in URL_VERSAO:
        return False
    try:
        req = urllib.request.Request(
            URL_VERSAO, headers={"User-Agent": "otimizador-3mf"}
        )
        with urllib.request.urlopen(req, timeout=4) as resp:
            dados = json.loads(resp.read().decode("utf-8"))

        versao_remota = dados.get("versao", VERSAO_ATUAL)
        if versao_tupla(versao_remota) <= versao_tupla(VERSAO_ATUAL):
            return False

        notas = dados.get("notas", "Melhorias gerais")
        print(f"\n🔄 Nova versão disponível: {versao_remota} (atual: {VERSAO_ATUAL})")
        print(f"   Novidades: {notas}")
        resposta = input("   Deseja atualizar agora? (s/N): ").strip().lower()
        if resposta != "s":
            return False

        caminho_atual = os.path.abspath(__file__)
        caminho_backup = f"{caminho_atual}.bak"
        caminho_temp = f"{caminho_atual}.tmp"

        urllib.request.urlretrieve(URL_SCRIPT, caminho_temp)
        with open(caminho_temp, "r", encoding="utf-8") as arq:
            codigo_novo = arq.read()

        if "def pegar_arquivo" not in codigo_novo:
            os.remove(caminho_temp)
            print("⚠️ Download inválido; atualização cancelada.")
            return False

        shutil.copy2(caminho_atual, caminho_backup)
        os.replace(caminho_temp, caminho_atual)
        print(f"✅ Atualizado para {versao_remota}! Rode o script novamente.")
        return True
    except Exception as erro:
        print(f"ℹ️ Sem checagem de atualização agora ({erro}). Seguindo offline.")
        return False


def pegar_arquivo(mensagem):
    entrada = input(mensagem).strip()
    encontrados = re.findall(r"['\"]([^'\"]+)['\"]", entrada)
    if encontrados:
        return encontrados[0]
    return entrada.lstrip("&").strip().strip('"').strip("'")


def definir_valor(config, chave, novo_valor):
    """Atualiza a chave mantendo o tipo (string ou lista) usado no .3mf."""
    if chave not in config:
        return False, None
    atual = config[chave]
    if isinstance(atual, list):
        if len(atual) == 0:
            return False, None
        antes = atual.copy()
        config[chave] = [str(novo_valor) for _ in atual]
        return True, f"{antes}  --->  {config[chave]}"
    antes = atual
    config[chave] = str(novo_valor)
    return True, f"{antes}  --->  {novo_valor}"


def main():
    print(f"=== Otimizador .3MF P1S (v{VERSAO_ATUAL}) ===")
    if verificar_atualizacao():
        return

    arquivo_destino = pegar_arquivo(
        "1. Arraste o arquivo .3MF da peça e aperte Enter: "
    )
    if not os.path.isfile(arquivo_destino):
        raise FileNotFoundError(f"Arquivo não encontrado: {arquivo_destino}")

    instrucao = (
        input(
            "2. Instrução extra (ex: 'organico', 'resistente', 'rapido', "
            "'sem suporte', 'com ironing', 'temp 205' ou Enter para padrão): "
        )
        .strip()
        .lower()
    )

    ajustes_excelencia = {
        "layer_height": "0.12",
        "initial_layer_print_height": "0.20",
        "fuzzy_skin": "none",
        "ironing_type": "no ironing",
        "outer_wall_speed": "80",
        "wall_loops": "4",
        "sparse_infill_density": "25%",
        "sparse_infill_pattern": "gyroid",
        "brim_type": "outer_only",
        "brim_width": "5",
        "reduce_crossing_wall": "1",
        "travel_speed": "250",
        "enable_support": "1",
        "support_type": "tree(auto)",
        "support_style": "tree_slim",
        "support_on_build_plate_only": "1",
        "support_top_z_distance": "0.16",
    }

    if "organico" in instrucao or "orgânico" in instrucao:
        ajustes_excelencia["support_type"] = "tree(auto)"
        ajustes_excelencia["support_style"] = "tree_organic"

    if "suporte na peca" in instrucao or "suporte na peça" in instrucao:
        ajustes_excelencia["support_on_build_plate_only"] = "0"

    if (
        "resistente" in instrucao
        or "forte" in instrucao
        or "firme" in instrucao
    ):
        ajustes_excelencia["wall_loops"] = "5"
        ajustes_excelencia["sparse_infill_density"] = "35%"
        ajustes_excelencia["sparse_infill_pattern"] = "gyroid"

    if "rapido" in instrucao or "rápido" in instrucao:
        ajustes_excelencia["layer_height"] = "0.20"
        ajustes_excelencia["outer_wall_speed"] = "150"
        ajustes_excelencia["ironing_type"] = "no ironing"
        ajustes_excelencia["support_top_z_distance"] = "0.22"

    if "com ironing" in instrucao or "alisar topo" in instrucao:
        ajustes_excelencia["ironing_type"] = "top_surface"

    if "sem suporte" in instrucao:
        ajustes_excelencia["enable_support"] = "0"

    match_temp = re.search(r"temp\s*(\d{3})", instrucao)
    if match_temp:
        temp_escolhida = match_temp.group(1)
        ajustes_excelencia["nozzle_temperature"] = temp_escolhida
        ajustes_excelencia["nozzle_temperature_initial_layer"] = temp_escolhida

    pasta, nome = os.path.split(arquivo_destino)
    base, _ = os.path.splitext(nome)
    arquivo_final = os.path.join(pasta, f"{base}_corrigido.3mf")

    tem_geometria = False
    tem_config = False
    aplicados = []
    nao_encontrados = []
    alertas_filamento = {}

    with (
        zipfile.ZipFile(arquivo_destino, "r") as zip_in,
        zipfile.ZipFile(arquivo_final, "w") as zip_out,
    ):
        for item in zip_in.infolist():
            conteudo = zip_in.read(item.filename)
            if item.filename.startswith("3D/") and item.filename.endswith(
                ".model"
            ):
                tem_geometria = True
            if item.filename == "Metadata/project_settings.config":
                tem_config = True
                config_dest = json.loads(conteudo.decode("utf-8"))

                for chave_alerta in (
                    "nozzle_temperature",
                    "nozzle_temperature_initial_layer",
                    "filament_flow_ratio",
                    "fuzzy_skin",
                ):
                    if chave_alerta in config_dest:
                        alertas_filamento[chave_alerta] = config_dest[
                            chave_alerta
                        ]

                for chave, valor in ajustes_excelencia.items():
                    mudou, detalhe = definir_valor(config_dest, chave, valor)
                    if mudou:
                        aplicados.append(f"{chave}: {detalhe}")
                    else:
                        nao_encontrados.append(chave)

                conteudo = json.dumps(config_dest, indent=4).encode("utf-8")
            zip_out.writestr(item, conteudo, compress_type=item.compress_type)

    print("\n" + "=" * 60)
    print("✅ OTIMIZAÇÃO CONCLUÍDA!")
    print("=" * 60)
    print(
        "📦 Geometria 3D validada:"
        f" {'SIM' if tem_geometria else 'NÃO (Atenção!)'}"
    )
    print(
        "⚙️  Configuração encontrada:"
        f" {'SIM' if tem_config else 'NÃO (arquivo sem project_settings.config)'}"
    )
    print(f"💾 Arquivo pronto: {arquivo_final}\n")

    if alertas_filamento:
        print("🔎 VALORES ORIGINAIS DE ATENÇÃO NO .3MF:")
        for chave, valor in alertas_filamento.items():
            print(f"   • {chave}: {valor}")
        print()

    print("🛠️ MELHORIAS APLICADAS (Antes ---> Depois):")
    for item in aplicados:
        print(f"   • {item}")

    if nao_encontrados:
        print(
            "\n⚠️ CHAVES NÃO PRESENTES NESSE .3MF (mantidas no padrão do"
            " fatiador):"
        )
        print("   " + ", ".join(nao_encontrados))


if __name__ == "__main__":
    main()
