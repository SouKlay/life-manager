# Primeira versão do Life Manager (protótipo em terminal)

Dinheiro = float(input("Digite a quantidade de dinheiro que você tem (Atualmente): "))
print(f"Você tem R${Dinheiro:.2f} em sua conta atualmente.")

Metas = float(input("Digite a quantidade de dinheiro que você deseja economizar (Meta): "))
if Metas > Dinheiro:
    falta = Metas - Dinheiro
    print(f"Você ainda precisa de R${falta:.2f} para atingir essa meta.")
else:
    print(f"Parabéns! Você já tem o suficiente para a meta de R${Metas:.2f}.")
