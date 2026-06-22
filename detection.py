import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib
import os
import numpy as np
import cv2
import hailo
from hailo_apps_infra.hailo_rpi_common import (
    get_caps_from_pad,
    get_numpy_from_buffer,
    app_callback_class,
)
from hailo_apps_infra.detection_pipeline import GStreamerDetectionApp
import time
import serial
import threading
from live.Server import Server
from decision import decision
from Information_Sharing import information_sharing
from serial_reader import serial_reader
import socket

SEND_TO_ARDUINO = True
ARDUINO_PORT = '/dev/ttyACM0'
BAUD_RATE = 9600
f_mm = 4.74
L_mm = 230
sensor_width_mm = 6.45
distances = []
distancesTotal = 7

loop_message = ""

def loop_message_receiver():
    global loop_message
    udp_port = 23456
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", udp_port))
    print(f"Listening for loop messages on UDP port {udp_port}...")
    while True:
        data, addr = sock.recvfrom(1024)
        received = data.decode("utf-8").strip()
        if received:
            loop_message = received
            print(f"Received loop message: {loop_message}")

message_thread = threading.Thread(target=loop_message_receiver, daemon=True)
message_thread.start()

def print_object_attributes_and_methods(obj):
    attributes = dir(obj)
    
    print(f"Object type: {type(obj).__name__}\n")
    
    for attr in attributes:
        if not attr.startswith("__"): 
            value = getattr(obj, attr)
            if callable(value):
                print(f"?? Method: {attr}()")
            else:
                print(f"?? Attribute: {attr} = {value}")

if SEND_TO_ARDUINO:
    try:
        arduino_serial = serial.Serial(ARDUINO_PORT, BAUD_RATE, timeout=1)
        time.sleep(2)
        print("Connected to Arduino!")
        clear_serial = threading.Thread(target=serial_reader, args=(arduino_serial,), daemon=True)
        clear_serial.start()
    except Exception as e:
        print("Error connecting to Arduino:", e)
        SEND_TO_ARDUINO = False

streaming_server = Server(port=12345)
server_thread = threading.Thread(target=streaming_server.run, daemon=True)
server_thread.start()

print("Streaming server started.")

class user_app_callback_class(app_callback_class):
    def __init__(self):
        super().__init__()
        self.new_variable = 42
        self.use_frame = True
    
    def new_function(self):
        return "The meaning of life is dodo"

def app_callback(pad, info, user_data):
    global loop_message
    direction = "N"
    D_m = 0
    buffer = info.get_buffer()
    if buffer is None:
        return Gst.PadProbeReturn.OK

    user_data.increment()
    print(f"Frame count: {user_data.get_count()}")

    format, width, height = get_caps_from_pad(pad)

    frame = None
    if format is not None and width is not None and height is not None:
        frame = get_numpy_from_buffer(buffer, format, width, height)
    
    if frame is None:
        print("Frame is None, creating dummy frame")
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)    

    roi = hailo.get_roi_from_buffer(buffer)
    detections = roi.get_objects_typed(hailo.HAILO_DETECTION)
    detection_count = 0
    
    for detection in detections:
        class_id = detection.get_class_id()
        print("class_id is", class_id)
        label_dict = {1: "Cat", 2: "Mouse", 3: "Tamror"}
        label = label_dict.get(class_id, "unknown")
        confidence = detection.get_confidence()
        if confidence < 0.50:
            continue
        print(label)
        bbox = detection.get_bbox()
        x1 = bbox.xmin() 
        y1 = bbox.ymin()
        x2 = bbox.xmax()
        y2 = bbox.ymax()
        
        normalized_object_width = bbox.width()
        if normalized_object_width == 0:
            print("Invalid object width, skipping detection")
            continue

        object_width_mm = normalized_object_width * sensor_width_mm

        D_mm = ((f_mm * L_mm) / object_width_mm) * 2
        D_m = D_mm / 1000.0
        while len(distances) < distancesTotal:
            distances.append(D_m)
        distances.pop(0)

        distances.append((3*D_m+2*distances[distancesTotal-2])/5)
        D_m= sum(distances)/distancesTotal
        print(f"Distance (D): {D_m:.2f} meters")
        print(label)
        print(distances)
        x_center = (x1 + x2) / 2
        print(f"x_center*100: {int(x_center * 100)}")
        print(information_sharing.level)
        
        if information_sharing.level == 0 and label == "Cat" or information_sharing.level == 2 and label == "Tamror" or information_sharing.level == 3 and label == "Cat" or  information_sharing.level == 4 and label == "Tamror":
            if x_center < 0.35:
                direction = "L"
            elif x_center > 0.65:
                direction = "R"
            else:
                direction = "F"

        detection_count += 1

    current_message = loop_message
    loop_message = ""

    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    streaming_server.update_frame(frame)
    user_data.set_frame(frame)
    
    if SEND_TO_ARDUINO:
        try:
            direction = decision(direction,D_m,current_message)
            print(direction)
            command = direction + "\n"
            arduino_serial.write(command.encode('utf-8'))
            arduino_serial.flush()
        except Exception as e:
            print("Error sending data to Arduino:", e)
        
    return Gst.PadProbeReturn.OK

if __name__ == "__main__":
    user_data = user_app_callback_class()
    app = GStreamerDetectionApp(app_callback, user_data)
    app.run()