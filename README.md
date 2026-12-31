<p align="center"><img src="capturas/portada.png" alt="Generador de boletas 2.0"></p>

<h1 align="center">Generador de boletas</h1>
<p align="center"><b>koy · software de libertad</b> · versión 2.1.0<br>
<i>El software debería ser para todos, no solo para quienes pueden pagarlo</i></p>

Programa gratuito para Windows que genera boletas de rifa con números, las acomoda sobre tu propio diseño y las deja listas para imprimir y cortar.

> **Nueva versión 2.0:** hecha de nuevo, con el PDF en segundos y la vista previa igual que el papel. [Mira todas las novedades](NOVEDADES.md).

<p align="center"><img src="capturas/presentacion.gif" width="640" alt="Presentación del programa"></p>
<p align="center"><img src="capturas/generar.png" width="800" alt="Pantalla Generar boletas"></p>

## Descargar

Ve a [Releases](../../releases), descarga `GeneradorBoletas.zip`, descomprímelo y abre `GeneradorBoletas.exe`. No necesita instalación.

La primera vez Windows puede decir "Windows protegió su PC": haz clic en **Más información → Ejecutar de todas formas**. El aviso sale porque el programa no tiene firma digital de pago.

## Cómo funciona

Todo está en una sola pantalla y la boleta siempre se ve tal como se va a imprimir:

1. **Elige un estilo** (tu imagen con sus números y textos ya acomodados) y la **fecha**: con un estilo de lunes, un botón pone el próximo lunes.
2. **Revisa** la boleta y, si quieres, acomódala o ve la hoja completa.
3. **Generar**: en unos segundos crea una carpeta con la fecha del sorteo, con el PDF listo para imprimir, la generación guardada (`.gnb`) y la lista de números sobrantes. El avance se ve del 1 al 100 %.

## Opciones

### Generar boletas
- 3, 4 o 5 dígitos (del 000 al 99999).
- De 1 a 25 números por boleta, repartidos en 1, 2 o 4 cuadros.
- De 1 a 30 boletas por hoja; las columnas se acomodan solas para que las boletas salgan lo más grandes posible.
- Números en secuencia o al azar, con secuencia solo en el primer número o en todos.
- Textos impresos en cada boleta: fecha, teléfono, nombre de la rifa, caducidad y un código de 17 dígitos.
- Hasta 10 **copias mezcladas**: boleteras con los mismos números revueltos, cada una distinta a las demás y en su carpeta, dentro de la de la generación.
- Recuerda lo último que escribiste, la última carpeta y el último estilo.

### Acomodar la plantilla
- Acepta imágenes jpg, png, webp y pdf.
- **Acomodar solo**: busca los recuadros de tu imagen y centra ahí los números, el teléfono y la fecha.
- Arrastra cada cosa; se pega al centro de los recuadros y a las orillas de lo demás. También con las flechas del teclado.
- Letra, tamaño, color y negrita. Los colores se toman de tu propia imagen con un clic.
- Acercar, deshacer y rehacer.
- **Hoja completa**: papel Carta, Oficio, Legal o A4, horizontal o vertical, márgenes en centímetros y centrado, viendo la hoja como sale de la impresora.

<p align="center"><img src="capturas/editor.png" width="800" alt="Acomodar la plantilla"></p>
<p align="center"><img src="capturas/hoja.png" width="800" alt="Hoja completa"></p>

### Estilos
- **Guardar como estilo** guarda todo: la imagen, los textos, las posiciones, las letras, el QR, las medidas de la hoja y los números.
- Se ordenan en **carpetas** (una por ciudad, por ejemplo) y cada uno puede tener su día de la semana.
- Los que eliminas se van a la **papelera** y se pueden recuperar.

### Código QR
- Escribe un enlace (página, WhatsApp, Facebook…) y el programa hace el QR al momento.
- Se imprime en cada boleta, con el tamaño y el lugar que elijas, o se guarda como imagen.
- El QR lleva el enlace adentro, así que no caduca: funciona mientras el enlace exista.

<p align="center"><img src="capturas/qr.png" width="800" alt="Generador de código QR"></p>

### Volver a imprimir, mezclar y revisar
- **Generaciones**: todo lo que has impreso. Desde ahí se abre, se vuelve a imprimir o se mezcla. Si mueves una carpeta, el programa la busca.
- **Volver a imprimir** y **Mezclar números** tienen los mismos controles que Generar.
- **Buscar número**: dice en qué boleta, hoja y cuadro quedó un número y muestra la boleta completa.
- **Verificar código**: comprueba que el código de una boleta corresponde a su fecha.
- **Revisar repetidos**: confirma que ningún número aparezca en más de una boleta.

### Personalizar
- Tema claro u oscuro, color y tamaño de la interfaz; se ven al momento.
- Contraseña opcional que el programa pide cada vez que se abre.
- **Exportar todo**: una sola carpeta (o un .zip) con estilos, fondos, acomodos, carpetas, contraseña y ajustes. Se importa en otra computadora y queda igual.
- Funciona sin internet y se acomoda a pantallas chicas de laptop.

<p align="center"><img src="capturas/personalizar.png" width="800" alt="Personalizar"></p>

## Usar el código

Requiere Python 3 en Windows.

```
cd generador
pip install -r requirements.txt
python app.py
```

Pon tus imágenes de boleta en `generador/fondos/`. Para armar el .exe se usa PyInstaller.

Pruebas: `python test_motor.py` (números, PDF, estilos) y `python test_ventana.py` (la ventana, con clics de verdad y datos inventados).

## Licencia

[GPL-3.0](LICENSE): puedes usarlo, copiarlo, modificarlo y compartirlo. Si compartes una versión modificada, debe seguir siendo libre y con su código abierto.
