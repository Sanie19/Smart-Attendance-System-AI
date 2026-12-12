import qrcode
import os 

BASE_URL = os.getenv(
    "ATTENDANCE_URL",
    "https://kinswoman-supernova-absurd.ngrok-free.dev"
)

CLASSROOM_ID = "SEEU-SKOPJE-01"

url =  f"{BASE_URL}/?classroom={CLASSROOM_ID}"

qr = qrcode.QRCode(
    version=1,
    box_size=10,
    border=4
)

qr.add_data(url)
qr.make(fit=True)

image = qr.make_image(
    fill_color="black",
    back_color="white"
)

image.save("classroom_qr.png")

print("QR code generated successfully!")
print("Classroom:", CLASSROOM_ID)
print("URL:", url)
