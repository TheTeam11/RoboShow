from Information_Sharing import information_sharing
import socket

ROBOT_A_IP = "192.168.50.10"
UDP_PORT = 23456
ROBOT_C_IP = "192.168.50.20"
first_hands_down = True
secend_hands_up = True

def decision(direction_travel, distance_object, current_message):
    global first_hands_down,secend_hands_up
    
    if current_message == "This_M":
        information_sharing.level = 8

    if first_hands_down == True:
        first_hands_down = False
        return "h"

    if secend_hands_up == True:
        secend_hands_up = False
        return "H"

    if information_sharing.level == 0:
        if direction_travel == "N":
            return "S"
        else:
            if distance_object >= 0.50:
                return direction_travel
            else:
                information_sharing.level = 1

    elif information_sharing.level == 1:
        if not information_sharing.return_h_once_level_one:
            information_sharing.return_h_once_level_one = True
            information_sharing.tern_on_magnet = True

        elif information_sharing.tern_on_magnet:
            information_sharing.tern_on_magnet = False
            information_sharing.level = 2
            return "M"
            
    elif information_sharing.level == 2:
        if direction_travel == "N":
            return "S"
        else:
            if distance_object >= 0.50:
                return direction_travel
            elif not information_sharing.tern_on_magnet and not information_sharing.tern_off_alredy:
                information_sharing.tern_off_alredy = True
                return "m"
            else:
                if information_sharing.loops < 3:
                    information_sharing.loops += 1
                    information_sharing.level = 0
                    information_sharing.return_h_once_level_one = False
                    information_sharing.tern_on_magnet = False
                    information_sharing.tern_off_alredy = False
                else:
                    information_sharing.level = 3

    elif information_sharing.level == 3:
        if direction_travel == "N":
            return "S"
        else:
            if distance_object >= 0.50:
                return direction_travel
            else:
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    message = "LOOPS_DONE"
                    sock.sendto(message.encode('utf-8'), (ROBOT_A_IP, UDP_PORT))
                    sock.close()
                    print("Sent 'LOOPS_DONE' to Robot A")
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    sock.sendto(message.encode('utf-8'), (ROBOT_C_IP, UDP_PORT))
                    sock.close()
                    print("Sent 'LOOPS_DONE' to Robot C")
                    information_sharing.level = 4
                    return "h"
                except Exception as e:
                    print("Error sending UDP message to Robot A:", e)
    
    elif information_sharing.level == 4:
        if distance_object <= 0.45 and not information_sharing.run_to_tamror_after_run:
            information_sharing.run_to_tamror_after_run = True
        elif information_sharing.run_to_tamror_after_run:
            if direction_travel == "N":
                return "S"
            elif distance_object >= 0.45:
                return direction_travel
            
    return "N"
