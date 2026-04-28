<?php
// ==========================================
// API CONFIGURATION & HEADERS
// ==========================================
header("Access-Control-Allow-Origin: *");
header("Content-Type: application/json; charset=UTF-8");
header("Access-Control-Allow-Methods: POST, GET");
header("Access-Control-Allow-Headers: Content-Type");

// ใช้ไฟล์ JSON ธรรมดาเก็บค่าล่าสุด แทนการใช้ Database ใน Phase 1
$dataFile = __DIR__ . '/current_plc_data.json';

$method = $_SERVER['REQUEST_METHOD'];

if ($method === 'POST') {
    // รับข้อมูล JSON จาก Python
    $raw_data = file_get_contents("php://input");
    $data = json_decode($raw_data, true);
    
    if (isset($data['action']) && $data['action'] === 'insert') {
        // เพิ่ม Timestamp ของ Server
        $data['created_at'] = date('Y-m-d H:i:s');
        
        // บันทึกทับลงไฟล์ JSON ทันที (เก็บเฉพาะค่าล่าสุด)
        if (file_put_contents($dataFile, json_encode([$data]))) {
            echo json_encode(["status" => "success", "message" => "Data updated directly to file"]);
        } else {
            echo json_encode(["status" => "error", "message" => "Failed to write file"]);
        }
    } else {
        echo json_encode(["status" => "error", "message" => "Invalid action"]);
    }

} elseif ($method === 'GET') {
    // ให้ Frontend ดึงค่าล่าสุดจากไฟล์
    if (file_exists($dataFile)) {
        $json_data = file_get_contents($dataFile);
        $data = json_decode($json_data, true);
        echo json_encode(["status" => "success", "data" => $data]);
    } else {
        echo json_encode(["status" => "success", "data" => []]);
    }
} else {
    echo json_encode(["status" => "error", "message" => "Method not allowed"]);
}
?>
