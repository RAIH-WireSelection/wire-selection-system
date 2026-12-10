-- Skema database Wire Selection System (struktur saja, tanpa data)
-- Import melalui phpMyAdmin atau: mysql -u root -p < wireselection.sql

CREATE DATABASE IF NOT EXISTS `wireselection` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE `wireselection`;

CREATE TABLE IF NOT EXISTS `logproses` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `user` varchar(255) DEFAULT NULL,
  `id_barcode` varchar(255) DEFAULT NULL,
  `data_current` varchar(10) DEFAULT NULL,
  `remaining` int(11) DEFAULT NULL,
  `counter` int(11) DEFAULT NULL,
  `siklus_selesai` int(11) DEFAULT NULL,
  `waktu_mulai` datetime DEFAULT NULL,
  `waktu_selesai` datetime DEFAULT NULL,
  `timer` varchar(20) DEFAULT NULL,
  `durasi_detik` int(11) DEFAULT NULL,
  `total_work_order` int(11) DEFAULT NULL,
  `sisa_bundle` int(11) DEFAULT NULL,
  `work_order` int(11) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `logdeteksi` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `id_proses` int(11) DEFAULT NULL,
  `username` varchar(255) DEFAULT NULL,
  `id_barcode` varchar(255) DEFAULT NULL,
  `data_current` varchar(20) DEFAULT NULL,
  `posisi_terdeteksi` varchar(10) DEFAULT NULL,
  `kondisi` varchar(10) DEFAULT NULL,
  `time_actual` datetime DEFAULT NULL,
  `timer` varchar(20) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_id_proses` (`id_proses`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
